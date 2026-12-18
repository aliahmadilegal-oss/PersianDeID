"""A synthetic, phone-only dry run. No file or model is read."""
from persiandeid.studio.studio_review import StudioReview

review = StudioReview("تلفن: ۰۹۱۲۳۴۵۶۷۸۹، ماده ۲۱۹ قانون مدنی".encode(), ".txt", "no-ai")
batch = review.configure({"fields": ["phone"]}, True)
if any(item["action"] == "REVIEW" for item in review.items):
    raise SystemExit("Open Studio for manual review.")
result = review.finish({**batch, "choices": {}})
assert "۰۹۱۲" not in result["draft"] and "۲۱۹" in result["draft"]
print(result["draft"])
