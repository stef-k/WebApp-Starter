"""Page boundaries for ordered application queries."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Pagination:
    """One-based page numbers and zero-based SQL offset."""

    total: int
    page: int
    per_page: int
    pages: int

    @property
    def limit(self):
        return self.per_page

    @property
    def offset(self):
        return (self.page - 1) * self.per_page

    @property
    def has_prev(self):
        return self.page > 1

    @property
    def has_next(self):
        return self.page < self.pages

    @property
    def prev_page(self):
        return self.page - 1 if self.has_prev else None

    @property
    def next_page(self):
        return self.page + 1 if self.has_next else None


def paginate(total: int, page: int = 1, per_page: int = 25) -> Pagination:
    """Clamp to an existing page, using page one for an empty result."""
    if any(type(n) is not int for n in (total, page, per_page)):
        raise TypeError("Pagination requires integers")
    if total < 0 or per_page < 1:
        raise ValueError("Expected a nonnegative total and a positive page size")
    pages = max(1, (total + per_page - 1) // per_page)
    return Pagination(total, min(max(1, page), pages), per_page, pages)
