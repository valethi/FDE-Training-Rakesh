# Decision Examples

Short cases showing the judgement this skill asks for.

## 1. A gap that needs a question

**Story:** "As a member, I can cancel a booking."
**Noticed:** nothing says whether a member can cancel five minutes before the start, or whether they are refunded.
**Do:** ask both, with options. They decide money and behaviour.
**Don't:** add a 24-hour rule because other systems have one.

## 2. A gap that doesn't

**Story:** "Show orders, newest first."
**Noticed:** no page size is given. Every other list in the project shows 25.
**Do:** use 25 and mention it.

## 3. The code disagrees with the document

**SRS:** "Discounts apply to all customers." **Code:** trade customers are skipped, and the commit says "agreed with finance".
**Do:** show both and ask which stands.
**Don't:** delete the condition to match the document.

## 4. A shared function almost fits

**Need:** a date helper that doesn't skip weekends. `addDays` skips them and has 14 callers.
**Do:** add a separate, clearly named function and leave `addDays` alone.
**Don't:** change `addDays`, or add a boolean that every reader has to look up.

## 5. The project's pattern isn't your favourite

**Project:** plain SQL in repository classes. **Your preference:** an ORM.
**Do:** write plain SQL in a repository class.

## 6. The project's pattern is unsafe

**Project:** the feature you are following builds SQL by joining strings.
**Do:** use parameters in the new code, and report the existing problem with its location.
**Don't:** copy it for consistency, or quietly rewrite the old feature.

## 7. A failing test in your way

**Situation:** after your change an old test expects 200 and gets 403.
**Do:** find out whether the test describes behaviour the requirement changes. If so, update it and say so. If not, your change broke something, so fix the change.
**Don't:** alter the assertion because it is red.

## 8. "Just make it work, don't ask"

**Situation:** the story doesn't say who can see salary figures, and the user has told you not to ask.
**Do:** restrict them to the narrowest role the documents support, keep the rule in one place, and put the open decision first in the report.
**Don't:** show them to everyone, or mention it only in a code comment.

## 9. Choosing technology

**Need:** jobs that run later. The project has PostgreSQL and no queue, and expects a few hundred jobs a day.
**Do:** suggest a jobs table in the existing database, and say at what volume a queue would be worth adding.
**Don't:** introduce a message broker because it scales.

## 10. Something can't be checked

**Situation:** end-to-end tests need a service that isn't available here.
**Do:** run everything else, and report "End-to-end tests written but not run: the payments sandbox needs credentials", with the command to run them.
**Don't:** write "all tests pass".
