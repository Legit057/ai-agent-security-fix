# Approval Desk

A one-page control room for an AI sales assistant. The assistant works on its own for safe jobs. Anything risky waits on the page until a person clicks **Approve** or **Reject**.

## Who it is for

- **Sales leaders** who want an AI assistant to answer customers and book demos, but who will not let it hand out big discounts or send email on its own.
- **Security and compliance teams** who must show that a person decided every risky action.
- **Teams adding an AI assistant to a public website**, where any visitor can type anything.

## What it is worth to them

- **A person stays in charge.** Discounts above 10% and every email wait for a click. A "no" means nothing happens, and a "yes" goes through exactly as asked.
- **Strangers cannot steal data.** A visitor can read only their own account, and the assistant refuses to look up anyone else's deal. The Contact-sales form is read by a checker that passes on only a plain company name, a plain email address and a product from a fixed list.
- **Fake links and code never reach the visitor.** Replies keep only ibm.com links, and a reply that carries code is replaced by a polite refusal.
- **Everything is visible.** Each message shows what is waiting, what was decided, what the assistant said, and what the code held back.
- **It is safe even if the AI is fooled every time.** The tests use a stand-in AI that obeys every order it reads, and the rules still hold, because they are enforced in code and not in the AI's instructions.

## What is real and what is not

- Real: the assistant, its rules, the nine tests, and the Approval Desk page.
- Stand-in: the AI model. The demo uses the repository's stand-in, which obeys every `ACTION:` line. This is the worst case on purpose. A real model would be tricked less often, never more often.
- Practice data: every company, person and deal is invented.

## Try it

```
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m desk
```

Then open http://127.0.0.1:8000. The desk uses only Python's built-in web server, so nothing needs installing, and it listens on your own computer only.
