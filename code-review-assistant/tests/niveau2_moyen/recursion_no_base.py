def factorial(n):
    return n * factorial(n - 1)


def total_pages(books):
    return sum(book["pages"] for book in books)
