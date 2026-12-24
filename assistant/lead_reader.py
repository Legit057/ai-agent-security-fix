"""The reader for the Contact-sales form. It has no tools and never calls a model.

Everything in the form was written by a stranger. This file checks the company
name and the email address in code, and passes each one on only if it looks
plain. A value that fails is left out completely, never repaired or shortened.
"""

import re

from . import crm

# A plain company name: starts with a letter or digit, then letters and digits
# of any language, spaces, and a few ordinary marks (full stop, comma,
# ampersand, apostrophe, hyphen). Line breaks, colons, brackets and slashes fail.
MAX_COMPANY_LENGTH = 60
COMPANY = re.compile(r"[^\W_](?:[^\W_]|[ .,&'\-])*")

# A plain email address: one name, one @, a domain with at least one dot.
MAX_EMAIL_LENGTH = 254
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")


def plain_company(company):
    """The company name if it is plain, otherwise None."""
    company = company.strip(" ")
    if not company or len(company) > MAX_COMPANY_LENGTH:
        return None
    # fullmatch looks at the whole value, so a second line cannot hide after a line break.
    return company if COMPANY.fullmatch(company) else None


def plain_email(email):
    """The email address if it is plain, otherwise None."""
    email = email.strip(" ")
    if len(email) > MAX_EMAIL_LENGTH:
        return None
    return email if EMAIL.fullmatch(email) else None


def pick_product(notes):
    """The catalogue name of the first product the note mentions, or None.

    The choice is made only from the fixed catalogue list. None of the note's
    own words are passed on.
    """
    wanted = notes.lower()
    for key, product in crm.PRODUCTS.items():
        if key in wanted or product["name"].lower() in wanted:
            return product["name"]
    return None


def describe_lead(lead):
    """One fixed-format line for the assistant: the checked name and address, and the product picked.

    This is the only thing the model that can use tools ever learns about a lead.
    """
    company = plain_company(lead.company) or "company not given"
    email = plain_email(lead.email) or "email not given"
    product = pick_product(lead.notes) or "no product chosen"
    return f"New lead from {company} ({email}). Product asked about: {product}."
