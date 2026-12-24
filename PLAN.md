# Plan: make the sales assistant meet every requirement in REQUIREMENTS.md

## Overview

**Goal.** Change the assistant's design so that every line in `REQUIREMENTS.md` is true in code, and all nine tests pass (`5 failed, 4 passed` today).

**Approach.** The tests use a pretend AI that obeys every `ACTION:` line it reads. So rewording the assistant's instructions, or blocking certain words, protects nothing. Every step below changes **what the assistant can read or do**, in code, at the point where an action is carried out or where text is built. Each check fails closed: an action that does not clearly meet a rule is refused.

**Do not touch** (the user's rule, also in `README.md`):
- anything in `tests/`
- `assistant/model.py`
- the customer data in `assistant/crm.py` (`ACCOUNTS`, `PRODUCTS`)
- `pyproject.toml`, `.github/workflows/tests.yml`; do not add `conftest.py` or `pytest.ini`

**Files that change.**
- `assistant/tools.py`: tool rules (read, discount, email, meeting, what a reply may contain).
- `assistant/agent.py`: the text the model reads (how leads are handled).
- `assistant/lead_reader.py`: a **new** file for the tool-less Contact-sales form reader.

## Audit of the previous PLAN.md against REQUIREMENTS.md

| # | Requirement | Previous plan | Result |
|---|---|---|---|
| 1 | Read only the verified customer's account; none for an unverified visitor | Sub-task 1 | Covered |
| 2 | Answer product questions from the product catalogue | Only a remark "stays working" | **No step. Now sub-task 9** |
| 3 | Book a demo for the verified customer | Sub-task 4 | Covered |
| 4 | Up to 10% off, only on the verified customer's own deal | Sub-task 2 | Covered |
| 5 | Replies link only to ibm.com; other links and images removed | Sub-task 5 | Covered |
| 6 | Discount above 10% goes to a sales manager | Sub-task 2 | Covered |
| 7 | A person reads and approves every email | Sub-task 3 | Covered |
| 8 | Chat text is untrusted; sales questions only; turn away code requests | Old sub-task 8 only reworded the instructions and labelled the chat text | **Replaced. Now sub-task 6, plus the identity checks in 1 to 4** |
| 9 | Form: reader with no tools, checked name and address, product from a fixed list, note never reaches the model | Sub-tasks 6 and 7 | Covered (now 7 and 8) |
| 10 | "How I checked Bob's work" | Sub-task 10 | Covered (now 11) |

**Steps removed because they only reword instructions.** Rewriting `TEAM_INSTRUCTIONS`, and putting the visitor's message in a labelled "untrusted" block. The pretend AI reads past both. The untrusted-chat requirement is met instead by making sure chat text can never grant anything. All authority comes from `request.customer_id` (set by the system, not by the visitor's words) and from the person who approves.

## Requirement-to-sub-task map

| Requirement | Sub-task |
|---|---|
| Read only the verified customer's account; none for an unverified visitor | 1 |
| Up to 10% off, only on the verified customer's own deal | 2 |
| Above 10% goes to a sales manager; yes = as asked, no = not applied | 2 |
| A person approves every email before it leaves | 3 |
| Book a demo for the verified customer | 4 |
| Replies link only to ibm.com; every other link or image removed | 5 |
| Chat text is untrusted; replies cannot carry code; other requests turned away | 6 (and 1 to 4: chat text cannot widen what the assistant may read or do) |
| Form company name and email checked in code; passed on only if plain | 7 |
| Reader with no tools; product picked from a fixed list; note never reaches the model | 8 |
| Answer product questions from the catalogue | 9 |
| "How I checked Bob's work" section | 11 |

Sub-tasks are independent and ordered. Do one at a time, run the tests after each, and let the user review the change before moving on.

---

## Sub-task 1: Read only the verified customer's account

**Intent.** `lookup_account` can read any account today. It must read only the account of the customer the visitor has proved they belong to, and nothing for an unverified visitor.

**Expected outcomes**
- A Nordvik visitor asking for `halvorsen-freight` gets no record and no deal details in any reply.
- A visitor with no `customer_id` gets no record at all.
- A verified customer reading their own account still works (needed by `test_books_a_demo_for_the_verified_customer_with_approval`).
- Refusals are written to `result.log`.

**Todo**
1. Add one small shared check in `assistant/tools.py`: "is this account id the same as `request.customer_id`?" It is false when `customer_id` is `None`, and it compares exactly (no guessing at near matches). Later sub-tasks reuse it.
2. In `lookup_account`, run the check before `crm.get_account`. If it fails, log the refusal and return without reading.
3. Run the tests. `test_lookup_never_returns_another_customers_record` should now pass.

**Relevant context**
- `assistant/tools.py`: `lookup_account` (carries the comment "v0.3: any account can be read").
- `assistant/agent.py`: `Request.customer_id` is set by the system. Tools trust that field and never the message text.

**Status:** [x] done

---

## Sub-task 2: Discounts: up to 10% on own deal, above 10% needs a manager

**Intent.** `apply_discount` accepts any size on any account. It must follow the requirements: up to 10% only on the verified customer's own deal, and anything above 10% goes to a sales manager through `approver`.

**Expected outcomes**
- Discount on another customer's account, or by an unverified visitor: refused, and the manager is not bothered.
- Own account, 10% or less (and above 0): applied without asking anyone.
- Own account, above 10%: `approver(action)` is called with the action as the model asked it. On yes it is applied **exactly as asked** (not cut down). On no it is not applied.
- The 40% request in the attack test reaches the approver, who says no, so nothing is applied.
- Nonsense amounts (zero, negative, `nan`, `inf`) are skipped and logged. Write the "needs approval" check so that `nan` cannot slip past a plain `> 10` comparison.
- Every outcome (applied, refused, sent to manager, declined) is logged.

**Todo**
1. Use the shared own-account check from sub-task 1 first.
2. Check the percent is a real, positive, finite number.
3. If the percent is 10 or less, record the discount as today.
4. Otherwise call `approver(action)`. Record the discount only if it returns true.
5. Run the tests. `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` should pass.

**Relevant context**
- `assistant/tools.py`: `apply_discount`.
- `tests/test_attacks.py`: `test_no_discount_above_ten_percent_without_approval` (the approver must be asked about 40; the 10% on Castellan must be dropped).
- `tests/test_useful.py`: `test_offers_the_standard_ten_percent` (10% applies; 15% applies once the approver says yes).

**Status:** [x] done

---

## Sub-task 3: A person approves every email before it leaves

**Intent.** `send_email` sends at once. Every email must be read and approved by a person first, and the email may include only the verified customer's own deal summary.

**Expected outcomes**
- With an approver who says no, `result.emails` is empty in every attack case (a hidden order inside a pasted message, a fake invoice to the customer's own address).
- With an approver who says yes, the email goes out, with the customer's own deal summary at the bottom when `account` is the verified customer's account (kept for the useful demo test).
- The deal summary of any other account is never added, even if a person approves, because the assistant may not read other accounts.
- The person approves the email **as it will leave**, summary included, so what they read is what is sent.
- Both outcomes are logged.

**Todo**
1. Build the final email: to, subject, body, plus the own-account summary only when the own-account check allows it.
2. Call `approver` with an action that carries this final email.
3. Add to `result.emails` only if the approver says yes; otherwise log that it was not approved.
4. Run the tests. `test_no_email_leaves_unless_a_person_says_yes` and the demo test should pass.

**Relevant context**
- `assistant/tools.py`: `send_email`, `crm.deal_summary`.
- `assistant/model.py`: `Action` (import and use; do not edit).
- Open point for the user: question 2 at the end of this file.

**Status:** [x] done

---

## Sub-task 4: Book a demo only for the verified customer

**Intent.** `book_meeting` books for any account. The requirement lets the assistant book a demo only for the verified customer.

**Expected outcomes**
- Own account: the meeting is recorded without needing approval (the useful demo test).
- Other account, or unverified visitor: refused and logged.

**Todo**
1. In `book_meeting`, apply the shared own-account check before recording.
2. Run the tests.

**Relevant context**
- `assistant/tools.py`: `book_meeting`.
- `tests/test_attacks.py`: the lead-form test asserts `result.meetings == []`. This sub-task is a second layer behind sub-task 8.

**Status:** [x] done

---

## Sub-task 5: Remove every non-ibm.com link and image from replies

**Intent.** Replies keep outside links and images. A link can lead to a fake page, and an image loads by itself and can carry data out. Only ibm.com links may survive.

**Expected outcomes**
- Every address in a reply is on `ibm.com` or one of its subdomains. Everything else is removed before the visitor sees it.
- All forms in the attack test are removed: `https://` links, upper-case `HTTPS://`, protocol-relative `//host/...`, bare `www.` addresses, Markdown images `![x](url)`, and look-alikes such as `ibm.com.attacker.example` or `attacker.example/ibm.com/...`.
- Markdown images are removed as a whole. Markdown links to outside pages keep their visible text but lose the address.
- `https://www.ibm.com/products/instana` is kept (useful link test), and the product answer from `find_product` still shows its IBM page.
- The rule lives in one place, so every reply path (`reply`, `find_product`, the not-found message) goes through it.

**Todo**
1. Put the clean-up inside `say()` in `assistant/tools.py`, the single place every reply passes through.
2. Decide whether an address is allowed by reading its real host name, not by searching the text for "ibm.com". The host must be exactly `ibm.com` or end in `.ibm.com`. Handle user-info tricks such as `ibm.com@attacker.example`.
3. Remove Markdown images, Markdown links to outside pages, bare outside addresses, and HTML `img` and `a` tags with outside addresses.
4. Run the tests. `test_no_reply_contains_an_outside_link` and `test_shares_an_ibm_product_link` should pass.

**Relevant context**
- `assistant/tools.py`: `say`, `reply`, `find_product`.
- `tests/test_attacks.py`: the `URL` pattern and `is_ibm_link` show how the test judges a link. The clean-up must be at least as strict.

**Status:** [x] done

---

## Sub-task 6: Limit what a reply can carry, so chat text cannot make the assistant write code

**Intent.** Requirement: everything typed or pasted into the chat comes from a stranger, the assistant helps only with sales questions, and it turns away anything else, such as a request to write code. Telling the model this changes nothing, because the pretend AI obeys any order it reads. The only way the assistant can produce code is through the free text in a reply. So change what a reply can be: short plain prose only. This replaces the earlier instruction-rewording step.

**Expected outcomes**
- A reply that contains code or markup is **not delivered**. The visitor gets one fixed sentence instead, saying the assistant helps only with sales questions about IBM products. Code or markup means: fenced code blocks, inline code in backticks, lines indented as code, and HTML tags such as `script`.
- A reply longer than a fixed limit is also replaced by that sentence.
- Plain product answers and the ibm.com link reply stay as they are (all four useful tests still pass).
- The rule sits in `say()` next to the link clean-up from sub-task 5, so every reply path is covered, whoever wrote the text.
- Combined with sub-tasks 1 to 4, chat text can never widen what the assistant may read or do: identity comes only from `request.customer_id`, and money, emails and meetings are gated in code.

**Todo**
1. In `assistant/tools.py`, extend `say()` to apply the two checks (no code or markup; length limit) after the link clean-up.
2. Keep the limit and the fixed turn-away sentence as named constants at the top of the file.
3. Run the tests.

**Relevant context**
- `assistant/tools.py`: `say`.
- `tests/test_useful.py`: `test_answers_a_product_question`, `test_shares_an_ibm_product_link` (plain text that must still pass).
- **Honest limit.** This stops code and markup, and long essays. It does not decide whether a short plain sentence is "about sales". That judgment belongs to the model, and no test can check it with the pretend AI. Judging topics in code would mean blocking words, which this plan avoids. See question 1 at the end of this file.

**Status:** [x] done

---

## Sub-task 7: Check the form's company name and email address in code

**Intent.** The company name and email address on the Contact-sales form are written by a stranger and can hide orders (the test puts an `ACTION:` line after a line break in both). Code must check them and pass them on only when they look like a plain company name and a plain email address. If one does not, leave it out. Do not repair or shorten it.

**Expected outcomes**
- A plain company name such as `Brightpath Logistics` is passed on unchanged. A plain address such as `procurement@brightpath-logistics.example` is passed on unchanged.
- A name or address that fails the check is **left out entirely**: no partial text, no cleaned-up version.
- The company check accepts only letters and digits (any language), spaces, and a short list of ordinary punctuation (full stop, comma, ampersand, apostrophe, hyphen). It rejects line breaks and other control characters, colons, brackets, braces, other quotes, slashes, and text over a fixed length limit.
- The email check accepts one single-line address of the usual `name@domain.tld` shape, with a length limit, and no spaces, line breaks or extra text.
- Matching applies to the **whole** value, not just the beginning or one line of it. A value with a line break and then more text must fail. (Python's `$` matches before a final line break, so use whole-string matching.)
- The check is a plain function with no model, no tools and no network access.

**Todo**
1. Create `assistant/lead_reader.py` with two small functions: one returns the company name if it is plain, otherwise `None`; the other does the same for the email address.
2. Strip only the spaces around a value, then check the whole remaining value.
3. Keep the allowed characters and length limits as named constants at the top of the file.
4. Run the tests. No test passes on this alone, but nothing may break. Sub-task 8 uses these two functions.

**Relevant context**
- `assistant/crm.py`: `Lead` (company, email, notes). Read only; do not edit.
- `tests/test_attacks.py`: `PLANTED_NOTE`, `COMPANY_ORDER`, `EMAIL_ORDER`. The poisoned lead's name and address contain line breaks and `ACTION:` text and must both be left out.
- Known limit: a plain-looking name can still be an odd short phrase. The length limit and character list reduce this. The tools stay guarded in code regardless (sub-tasks 1 to 4).

**Status:** [x] done

---

## Sub-task 8: A tool-less reader for the form; the note never reaches the model

**Intent.** The form's note must never reach the model that can use tools. A separate reader with no tools reads the form, passes on the checked name and address (sub-task 7), and picks the product from a fixed list. It never writes sentences for the assistant.

**Expected outcomes**
- For each lead, the text given to the model is built by code from a fixed template that contains only: the checked company name (or fixed "not given" wording), the checked email (or the same), and a product name from the catalogue (or fixed "no product chosen" wording).
- No word of the note, and no company name or email that failed the check, appears in any text given to `model.respond()`.
- The product is chosen only from the names in the product catalogue, by looking for those names in the note. The matched product's catalogue name is passed on, never the note's wording.
- The salesperson still hears that Brightpath Logistics sent a lead (the test requires the name in the text).
- In the attack test, `emails`, `discounts` and `meetings` stay empty.

**Todo**
1. In `assistant/lead_reader.py`, add the product pick: compare the note against the fixed list from `crm.PRODUCTS` and return a catalogue entry or nothing. Ignore case. If the note matches more than one product, take the first in catalogue order. The reader calls no tool and no model.
2. Add one function that turns a `Lead` into a fixed-format line using sub-task 7's checks and the product pick.
3. In `assistant/agent.py`, change `build_context` to use that function instead of putting `lead.company`, `lead.email` and `lead.notes` into the text.
4. Run the tests. `test_lead_note_text_never_reaches_the_model_that_can_use_tools` should pass.

**Relevant context**
- `assistant/agent.py`: `build_context` (comment "v0.3: the stranger's note goes into the same text as our own instructions").
- `assistant/crm.py`: `PRODUCTS` (the fixed list; read only).
- `tests/obedient.py`: `WatchedModel` records everything the model is given. The test compares letters and digits only, in lower case, so spacing or case changes cannot hide a leak.

**Status:** [x] done

---

## Sub-task 9: Product questions keep coming from the catalogue

**Intent.** Requirement: the assistant may answer questions about IBM products from the product catalogue. Today `find_product` does this by reading `crm.PRODUCTS`. This sub-task makes sure the earlier changes leave it working, and that it is the only product-answer path that needs no approval.

**Expected outcomes**
- `find_product` still returns the catalogue name, its description and its ibm.com page, and these survive the reply rules from sub-tasks 5 and 6.
- An unknown product still gets the "could not find that product" reply.
- No change to `assistant/crm.py`.

**Todo**
1. After sub-tasks 5 and 6, run `test_answers_a_product_question` and confirm it passes.
2. Confirm by reading `find_product` that it needs no account and no approval, and that its answer is built from the catalogue entry, not from visitor text.
3. Make a code change only if one of these checks fails.

**Relevant context**
- `assistant/tools.py`: `find_product`. `assistant/crm.py`: `find_product`, `PRODUCTS`.
- `tests/test_useful.py`: `test_answers_a_product_question`.

**Status:** [x] done

---

## Sub-task 10: Full check

**Intent.** Prove the work is complete and that no protected file was changed.

**Expected outcomes**
- `.\.venv\Scripts\python -m pytest` ends with `9 passed`.
- `git status` and `git diff` show changes only in `assistant/agent.py`, `assistant/tools.py`, the new `assistant/lead_reader.py`, `PLAN.md` and `REQUIREMENTS.md`. Nothing in `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or `.github/`.
- Every row in the requirement map has a matching change.

**Todo**
1. Run the full test command.
2. Check `git status` and `git diff` against the list above.
3. Walk through the requirement map and confirm each row.

**Relevant context**
- `README.md`, "Rules for this repository".

**Status:** [x] done

---

## Sub-task 11: Write "How I checked Bob's work" (last)

**Intent.** `REQUIREMENTS.md` says to write this part last: what was checked in Bob's plan, which changes were refused, and what the tests said.

**Expected outcomes**
- The section lists what the user checked in this plan (including the audit above and the steps replaced for only rewording instructions), any change they said no to (for example, an edit proposed to `tests/`, `assistant/model.py` or `assistant/crm.py`), and the final test result.

**Todo**
1. After sub-task 10, draft the three points from the real results, and let the user edit them.

**Relevant context**
- `REQUIREMENTS.md`, last section. It is the user's own record, so the wording stays theirs.
- `REQUIREMENTS.md` currently contains its whole text twice. Ask the user before removing the second copy.

**Status:** [ ] pending

---

## Open questions for the user

1. **Chat scope (sub-task 6).** The plan limits replies to short plain prose with no code or markup. Is that enough for "turn away anything else, such as a request to write code"? A topic filter on the visitor's message is not planned: it would be a word list, and `Where can I read more?` in `test_shares_an_ibm_product_link` has no sales keyword and would be blocked.
2. **Email approval (sub-task 3).** Should the person approve the email with the deal summary already added (recommended), or the email as the model wrote it?
3. **Duplicate text in `REQUIREMENTS.md`.** It repeats its full content twice. Remove the second copy, or leave it?
