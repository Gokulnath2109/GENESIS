from typing import Any


def _group_words_into_lines(words: list[dict[str, Any]], y_tolerance: float = 4.0) -> str:
    if not words:
        return ""
    sorted_words = sorted(words, key=lambda w: (round(float(w["top"]) / y_tolerance), float(w["x0"])))
    lines: list[list[dict[str, Any]]] = []
    current_line: list[dict[str, Any]] = []
    current_top: float | None = None

    for w in sorted_words:
        top = float(w["top"])
        if current_top is None or abs(top - current_top) <= y_tolerance:
            current_line.append(w)
            if current_top is None:
                current_top = top
        else:
            lines.append(sorted(current_line, key=lambda item: float(item["x0"])))
            current_line = [w]
            current_top = top

    if current_line:
        lines.append(sorted(current_line, key=lambda item: float(item["x0"])))

    return "\n".join(" ".join(str(w["text"]) for w in line) for line in lines)


def extract_reading_order_text(page: Any) -> tuple[str, str]:
    """
    Reconstructs logical reading order on a pdfplumber page.
    Detects two-column academic layouts when words cluster cleanly on either side
    of the page midpoint; otherwise falls back to standard top-to-bottom order.
    Returns (text, method_note).
    """
    words = page.extract_words() or []
    if len(words) < 12:
        return (page.extract_text() or ""), "pdfplumber_default"

    width = float(page.width or 612.0)
    mid = width / 2.0
    gutter_margin = 10.0

    left_words = [w for w in words if float(w["x1"]) <= mid + gutter_margin]
    right_words = [w for w in words if float(w["x0"]) >= mid - gutter_margin]
    spanning = [
        w
        for w in words
        if float(w["x0"]) < mid - gutter_margin and float(w["x1"]) > mid + gutter_margin
    ]

    is_two_column = (
        len(left_words) >= 8
        and len(right_words) >= 8
        and len(spanning) == 0
    )

    if is_two_column:
        left_text = _group_words_into_lines(left_words)
        right_text = _group_words_into_lines(right_words)
        combined = "\n\n".join(part for part in (left_text, right_text) if part)
        return combined, "pdfplumber_two_column"

    return (page.extract_text() or _group_words_into_lines(words)), "pdfplumber_single_column"
