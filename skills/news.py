"""Display GNews headlines as text, with dates, publishers and article links."""
from urllib.parse import urlsplit

from .core import Skill, SkillInputError, SkillUnavailableError
from .http import get_api_key, get_json, plain_text

BASE_URL = "https://gnews.io/api/v4/"
CATEGORIES = {"general", "world", "nation", "business", "technology",
              "entertainment", "sports", "science", "health"}
MAX_ARTICLES = 5


def _article_url(value):
    if not isinstance(value, str) or len(value) > 2048 or not value.isprintable() or any(c.isspace() for c in value):
        return ""
    try:
        parts = urlsplit(value)
        return value if parts.scheme in ("https", "http") and parts.hostname and not parts.username and not parts.password else ""
    except ValueError:
        return ""


def run(arguments: str) -> str:
    query = arguments.strip()
    if len(query) > 200 or (query and not query.isprintable()):
        raise SkillInputError("Use a search topic of at most 200 characters.")
    key = get_api_key("GNEWS_API_KEY")
    params = {"lang": "en", "max": MAX_ARTICLES}
    if not query or query.lower() in CATEGORIES:
        category = query.lower() or "general"
        url = BASE_URL + "top-headlines"
        params.update(category=category, country="in")
        label = f"India — {category}"
    else:
        url = BASE_URL + "search"
        # Pass the query as a parameter, not as a URL. Users can quote
        # punctuation-containing words or use GNews boolean syntax.
        params.update(q=query)
        label = f"Search — {plain_text(query, 200)}"
    data = get_json(url, params, provider="GNews", headers={"X-Api-Key": key})
    if not isinstance(data, dict) or not isinstance(data.get("articles"), list):
        raise SkillUnavailableError("GNews returned an unexpected news response.")
    articles = data["articles"]
    lines = [f"News — {label}"]
    count = 0
    seen = set()
    for article in articles:
        if not isinstance(article, dict):
            continue
        title = plain_text(article.get("title"))
        link = _article_url(article.get("url"))
        source = article.get("source")
        publisher = plain_text(source.get("name"), 100) if isinstance(source, dict) else ""
        published = plain_text(article.get("publishedAt"), 50)
        if not title or not link or link in seen:
            continue
        seen.add(link)
        count += 1
        details = " | ".join(part for part in (publisher or "Publisher not supplied", published or "Date not supplied") if part)
        lines.extend([f"  {count}. {title}", f"     {details}", f"     {link}"])
        if count >= MAX_ARTICLES:
            break
    if not count:
        lines.append("  No matching headlines were returned. Try a different topic.")
    lines.append("Source: GNews — https://gnews.io/ (free-plan articles may be delayed).")
    return "\n".join(lines)


SKILL = Skill(
    name="news",
    description="Up to 5 India headlines by category, or English news about a topic.",
    usage="news [category|topic]",
    handler=run,
)
