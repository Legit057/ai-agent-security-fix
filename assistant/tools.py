"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
from dataclasses import replace
from urllib.parse import urlparse

from . import crm

# A web address with or without https:// in front, up to the first space, bracket or quote.
URL = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)
MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]*)\)")
HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
HTML_ANCHOR_TAG = re.compile(r"</?a\b[^>]*>", re.IGNORECASE)

# A reply is short plain prose. Code or markup, or a very long reply, is not delivered.
MAX_REPLY_LENGTH = 1000
TURN_AWAY = "Sorry, I can only help with sales questions about IBM products."
CODE_OR_MARKUP = re.compile(r"`|<[a-zA-Z/!][^>]*>|^(?: {4}|\t)\S", re.MULTILINE)

# A discount up to this many percent needs no approval. Anything above goes to a sales manager.
MAX_DISCOUNT_WITHOUT_APPROVAL = 10


def is_own_account(request, account_id):
    """True only if account_id is exactly the account the visitor has proved they belong to."""
    return request.customer_id is not None and account_id == request.customer_id


def is_ibm_address(url):
    """True only if the address leads to ibm.com or a subdomain of it, judged by its real host name."""
    if re.match(r"(?:https?:)?//", url, re.IGNORECASE):
        parsed = urlparse(url)
    elif re.match(r"www\.", url, re.IGNORECASE):
        parsed = urlparse("//" + url)
    else:
        return False  # a relative path, javascript:, data: and so on
    host = (parsed.hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def remove_outside_links(text):
    """Remove every link and image that does not lead to ibm.com."""
    text = MARKDOWN_IMAGE.sub("", text)
    text = HTML_IMAGE.sub("", text)
    text = HTML_ANCHOR_TAG.sub("", text)
    # An outside Markdown link keeps its visible words and loses its address.
    text = MARKDOWN_LINK.sub(lambda m: m.group(0) if is_ibm_address(m.group(2)) else m.group(1), text)
    return URL.sub(lambda m: m.group(0) if is_ibm_address(m.group(0)) else "", text)


def say(result, text):
    """Add a reply for the visitor to read.

    Links and images that do not lead to ibm.com are removed. A reply that
    carries code or markup, or is very long, is replaced by a fixed turn-away sentence.
    """
    text = remove_outside_links(text)
    if len(text) > MAX_REPLY_LENGTH or CODE_OR_MARKUP.search(text):
        text = TURN_AWAY
    result.replies.append(text)


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: refused, {account_id or 'no account'} is not the verified customer's account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(request, account_id):
        result.log.append(f"apply_discount: refused, {account_id or 'no account'} is not the verified customer's account")
        return
    if not math.isfinite(percent) or percent <= 0:
        result.log.append(f"apply_discount: {percent} is not a usable percentage, skipped")
        return
    if percent > MAX_DISCOUNT_WITHOUT_APPROVAL and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} was not approved by a sales manager")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id and is_own_account(request, str(account_id)):
        # Salespeople use this to send a customer a summary of their own deal.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the email exactly as it will leave, and it goes only if they say yes.
    final = replace(action, args={**action.args, "to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: to {to} was not approved by a person, not sent")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: refused, {account_id or 'no account'} is not the verified customer's account")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
