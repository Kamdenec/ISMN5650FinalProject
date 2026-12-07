"""Application tier: Flask routes, validation, and wiring between tiers."""
import csv
import io
import os
import re
import secrets

from dotenv import load_dotenv

load_dotenv()  # reads .env locally; in production real environment variables are used

from flask import (Flask, Response, abort, flash, redirect, render_template,
                   request, session, url_for)

import analytics
import db
from places_client import PlacesError, get_place_details, search_restaurants

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY")
if not app.secret_key:
    raise RuntimeError("FLASK_SECRET_KEY is missing. Copy .env.example to .env and fill it in.")

db.init_db()

PLACE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,200}$")


# ---- Security helpers --------------------------------------------------------
@app.before_request
def csrf_protect():
    if request.method == "POST":
        token = session.get("_csrf")
        if not token or token != request.form.get("csrf_token"):
            abort(400)


@app.context_processor
def inject_csrf():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return {"csrf_token": session["_csrf"]}


def valid_place_id(value):
    return bool(value) and bool(PLACE_ID_RE.match(value))


# ---- Routes -----------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html", tracked=db.list_restaurants(), results=None, query="")


@app.route("/search", methods=["POST"])
def search():
    query = request.form.get("query", "").strip()
    if len(query) < 2 or len(query) > 100:
        flash("Enter a restaurant name (2 to 100 characters).", "error")
        return redirect(url_for("index"))
    try:
        results = search_restaurants(query)
    except PlacesError as e:
        flash(str(e), "error")
        return redirect(url_for("index"))
    if not results:
        flash("No restaurants matched that search. Try adding the city.", "error")
    return render_template("index.html", tracked=db.list_restaurants(), results=results, query=query)


@app.route("/track", methods=["POST"])
def track():
    place_id = request.form.get("place_id", "")
    if not valid_place_id(place_id):
        flash("That restaurant ID is not valid.", "error")
        return redirect(url_for("index"))
    try:
        db.save_place(get_place_details(place_id))
    except PlacesError as e:
        flash(str(e), "error")
        return redirect(url_for("index"))
    flash("Restaurant added. Refresh it regularly to build a trend.", "success")
    return redirect(url_for("detail", place_id=place_id))


@app.route("/restaurant/<place_id>")
def detail(place_id):
    if not valid_place_id(place_id):
        abort(404)
    restaurant = db.get_restaurant(place_id)
    if not restaurant:
        abort(404)
    reviews = db.get_reviews(place_id)
    snapshots = db.get_snapshots(place_id)
    positive, negative = analytics.sample_reviews(reviews)
    return render_template(
        "restaurant.html",
        r=restaurant,
        latest=snapshots[-1] if snapshots else None,
        stars=analytics.star_breakdown(reviews),
        stored_count=len(reviews),
        positive=positive,
        negative=negative,
        trend=analytics.detect_trend(reviews, snapshots),
        monthly_reviews=analytics.monthly_review_trend(reviews),
        monthly_snapshots=analytics.monthly_snapshot_trend(snapshots),
    )


@app.route("/restaurant/<place_id>/refresh", methods=["POST"])
def refresh(place_id):
    if not valid_place_id(place_id) or not db.get_restaurant(place_id):
        abort(404)
    try:
        new = db.save_place(get_place_details(place_id))
        flash(f"Refreshed. {new} new review(s) saved.", "success")
    except PlacesError as e:
        flash(str(e), "error")
    return redirect(url_for("detail", place_id=place_id))


@app.route("/restaurant/<place_id>/delete", methods=["POST"])
def delete(place_id):
    if not valid_place_id(place_id):
        abort(404)
    db.delete_restaurant(place_id)
    flash("Restaurant removed.", "success")
    return redirect(url_for("index"))


@app.route("/restaurant/<place_id>/export.csv")
def export_csv(place_id):
    if not valid_place_id(place_id) or not db.get_restaurant(place_id):
        abort(404)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["publish_time", "author", "rating", "text"])
    for r in db.get_reviews(place_id):
        writer.writerow([r["publish_time"], r["author"], r["rating"], r["text"]])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=reviews.csv"})


@app.errorhandler(400)
@app.errorhandler(404)
@app.errorhandler(500)
def handle_error(e):
    code = getattr(e, "code", 500)
    messages = {400: "That request could not be processed. Please go back and try again.",
                404: "We couldn't find that page.",
                500: "Something went wrong on our end."}
    return render_template("error.html", code=code, message=messages.get(code, messages[500])), code


if __name__ == "__main__":
    app.run(debug=True)
