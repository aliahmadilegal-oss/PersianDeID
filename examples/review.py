"""A synthetic, phone-only dry run. No input file or model is read."""
import sys

from persiandeid.studio.studio_review import StudioReview


def main():
    review = StudioReview("تلفن: ۰۹۱۲۳۴۵۶۷۸۹، ماده ۲۱۹ قانون مدنی".encode(), ".txt", "no-ai")
    batch = review.configure({"fields": ["phone"]}, True)
    if any(item["action"] == "REVIEW" for item in review.items):
        raise SystemExit("Open Studio for manual review.")
    result = review.finish({**batch, "choices": {}})
    if result["draft"] != "تلفن: (حذف شده)، ماده ۲۱۹ قانون مدنی":
        raise SystemExit("Unexpected review result.")
    # Windows redirects may inherit a code page that cannot represent Persian.
    # Change only this command's stdout, never the terminal or Studio settings.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(result["draft"])


if __name__ == "__main__":
    main()
