"""Integration: Google Places API (New). Only the server ever calls Google."""
import os
import requests

BASE_URL = "https://places.googleapis.com/v1"
TIMEOUT = 10


class PlacesError(Exception):
    """Raised with a message that is safe to show to the user."""


def _headers(field_mask):
    key = os.environ.get("GOOGLE_PLACES_API_KEY")
    if not key:
        raise PlacesError("The Google Places API key is not configured on the server.")
    return {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": key,
        "X-Goog-FieldMask": field_mask,
    }


def _check(resp):
    if resp.ok:
        return
    if resp.status_code in (400, 403):
        raise PlacesError("Google rejected the request. Check the API key and that Places API (New) is enabled.")
    if resp.status_code == 404:
        raise PlacesError("That restaurant could not be found on Google.")
    if resp.status_code == 429:
        raise PlacesError("Google's request limit was reached. Please try again later.")
    raise PlacesError(f"Google returned an unexpected error ({resp.status_code}).")


def search_restaurants(query):
    """Text search. Returns up to 5 simple dicts."""
    mask = "places.id,places.displayName,places.formattedAddress,places.rating,places.userRatingCount"
    try:
        resp = requests.post(
            f"{BASE_URL}/places:searchText",
            headers=_headers(mask),
            json={"textQuery": query, "includedType": "restaurant", "maxResultCount": 5},
            timeout=TIMEOUT,
        )
    except requests.RequestException:
        raise PlacesError("Could not reach Google. Check your internet connection and try again.")
    _check(resp)
    return [
        {
            "place_id": p.get("id"),
            "name": p.get("displayName", {}).get("text", "Unknown"),
            "address": p.get("formattedAddress", ""),
            "rating": p.get("rating"),
            "review_count": p.get("userRatingCount", 0),
        }
        for p in resp.json().get("places", [])
        if p.get("id")
    ]


def get_place_details(place_id):
    """Overall rating, total review count, and the (up to 5) reviews Google returns."""
    mask = "id,displayName,formattedAddress,rating,userRatingCount,reviews"
    try:
        resp = requests.get(f"{BASE_URL}/places/{place_id}", headers=_headers(mask), timeout=TIMEOUT)
    except requests.RequestException:
        raise PlacesError("Could not reach Google. Check your internet connection and try again.")
    _check(resp)
    p = resp.json()
    reviews = []
    for r in p.get("reviews", []):
        if not r.get("name") or r.get("rating") is None or not r.get("publishTime"):
            continue  # skip malformed entries instead of crashing
        reviews.append({
            "review_id": r["name"],
            "author": r.get("authorAttribution", {}).get("displayName", "Anonymous"),
            "rating": int(r["rating"]),
            "text": r.get("text", {}).get("text", ""),
            "publish_time": r["publishTime"],
        })
    return {
        "place_id": p.get("id", place_id),
        "name": p.get("displayName", {}).get("text", "Unknown"),
        "address": p.get("formattedAddress", ""),
        "rating": p.get("rating"),
        "review_count": p.get("userRatingCount", 0),
        "reviews": reviews,
    }
