from pathlib import Path
import re

path = Path("app/tools.py")
source = path.read_text(encoding="utf-8")

start = source.index("def search_faqs(")
end = source.index("\ndef reschedule_session(", start)

replacement = '''def search_faqs(caller_id, role, args):
    query = require_string(args, "query").casefold()

    def normalize_words(text):
        words = re.findall(r"[a-z0-9]+", text.casefold())
        ignored = {"a", "an", "the", "is", "are", "how",
                   "what", "do", "does", "and", "i", "can",
                   "to", "of", "for", "in", "on", "my"}

        normalized = set()

        for word in words:
            if word in ignored:
                continue

            if word in {"rescheduling", "rescheduled", "reschedules"}:
                word = "reschedule"
            elif word.endswith("ies") and len(word) > 4:
                word = word[:-3] + "y"
            elif word.endswith("s") and len(word) > 3:
                word = word[:-1]

            normalized.add(word)

        return normalized

    query_words = normalize_words(query)
    matches = []

    for faq in DATA["faqs"]:
        audience = faq.get("audience", "all")

        if audience not in ("all", role):
            continue

        question_words = normalize_words(faq.get("question", ""))
        answer_words = normalize_words(faq.get("answer", ""))
        category_words = normalize_words(faq.get("category", ""))

        question_score = len(query_words & question_words) * 3
        answer_score = len(query_words & answer_words)
        category_score = len(query_words & category_words)

        score = question_score + answer_score + category_score

        if score > 0:
            matches.append((score, faq))

    matches.sort(
        key=lambda item: (
            item[0],
            item[1].get("updated_at", "")
        ),
        reverse=True
    )

    return {
        "results": [
            {
                "faq_id": faq["faq_id"],
                "question": faq["question"],
                "answer": faq["answer"],
                "updated_at": faq["updated_at"],
            }
            for score, faq in matches[:5]
        ]
    }
'''

source = source[:start] + replacement + source[end:]

source = source.replace(
    'return {"logs": logs}',
    'return {"entries": logs}'
)

path.write_text(source, encoding="utf-8")
print("Updated search_faqs and get_progress successfully.")
