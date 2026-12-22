# Example, part 1: The Conversation

A fictional property company, Northgate Homes. The user is Priya Nair, Operations Director. Each answer is numbered `T-n`, and the later documents cite those numbers. Notes in *italics* explain the analyst's choices and are not part of the chat.

---

**User:** We need a maintenance app for our tenants.

**Analyst:** Happy to help you work that out. I'll ask one question at a time; "I don't know" and "skip" are fine, and you can say "wrap up" whenever you like. What is happening today that makes you want one?

**User (T-1):** Tenants phone or email, the coordinators type it into a spreadsheet, and things get lost. Last quarter we had 63 complaints about requests nobody followed up, out of about 1,900 requests.

*"App" is recorded as a proposed solution, not a requirement.*

**Analyst:** So requests go missing between the first call and the repair, roughly 1 in 30 of them badly enough for a complaint. Six months after launch, what would tell you this had worked?

**User (T-2):** Fewer than 10 of those complaints a quarter. And urgent jobs attended within 4 hours. I don't know what we manage today.

*Missing baseline logged as Q-1. "Attended" is vague and logged as Q-11.*

**Analyst:** I'll note today's response time as something to find out. Who is involved between a tenant reporting a fault and it being fixed?

**User (T-3):** The tenant reports it. Four coordinators, led by Tom Alder, triage it and assign it. About 25 outside contractors do the work. I sign off the expensive jobs.

**Analyst:** What makes a job expensive enough to need you?

**User (T-4):** Anything over £500 needs my approval before the contractor starts. Emergencies go ahead and I review those afterwards.

*Two rules in one sentence. Who supplies the cost and what happens on refusal go to the log (Q-4, Q-10). The exception matters more, so it comes next.*

**Analyst:** Since emergencies skip approval, what counts as one?

**User (T-5):** That's the same as urgent. The coordinator decides: no heating in winter, a water leak, no power, or anything unsafe.

**Analyst:** Two coordinators could disagree about "winter". Does it have fixed dates?

**User (T-6):** 1 October to 31 March. And "unsafe" is the coordinator's judgement, but they have to note the reason.

**Analyst:** That's clear. Now take an ordinary, non-emergency request: what does the coordinator do with it, start to finish?

**User (T-7):** Check it's ours to fix. If it's the tenant's responsibility, reject it and tell them why. Otherwise set a priority, pick a contractor by trade, chase until it's done, and close it.

**Analyst:** What has to be true before a job can be closed?

**User (T-8):** The contractor uploads a photo and marks it complete, then the tenant confirms. If the tenant doesn't reply in 5 days, close it automatically. Here's an email from Tom about how it works now, by the way.

> *DOC-1, from Tom Alder:* "We close jobs as soon as the contractor says they're done. If we waited for tenants we'd have hundreds sitting open."

*A conflict outranks every other question.*

**Analyst:** Tom's email says jobs close as soon as the contractor is done, and you've said they wait for the tenant or 5 days. Which should apply?

**User (T-9):** Mine. The 5 days stops them piling up. I'll talk to Tom.

**Analyst:** Noted as your decision. What do you need to know about each request?

**User (T-10):** The property and unit, tenant's contact details, description, photos, category, priority, who it's assigned to, cost, and the date of every step.

**Analyst:** Does any of that already live in another system?

**User (T-11):** Properties, units and tenants are in PropBase. Contractor invoices go through the finance system, but leave that out for now.

**Analyst:** I'll put finance out of scope. You first mentioned an app: how do you picture tenants reporting a fault?

**User (T-12):** From a phone or computer browser, actually. Nobody wants to install something for one leak. And some of our older tenants will always phone, so coordinators must be able to log it for them.

*The "app" has become a browser service plus a phone route. Building from the first message would have been wrong.*

**Analyst:** When should a tenant hear from you?

**User (T-13):** By email when we've received it, when it's assigned, with the date, and when it's finished. Text messages would be nice but not essential.

*Tenants who always phone may not use email: logged as Q-8.*

**Analyst:** When would it hurt most if this was unavailable?

**User (T-14):** Nights. That's when the bad leaks happen, and tenants report around the clock. IT would have to give you a number. Also, our policy is to delete a tenant's personal data 2 years after they leave.

**Analyst:** I'll take the availability figure to IT. Is there a date this has to meet?

**User (T-15):** Live before 1 October 2027, when the heating season starts. The budget isn't approved yet.

**Analyst:** If only half of it could be ready by then, what could you not go live without?

**User (T-16):** Reporting, triage, assignment, approval, closing jobs properly, and the emails. A monthly dashboard of response times should follow. Texts could wait. Contractor ratings, not this time.

**Analyst:** Let me play it back:
- Tenants report by browser, or a coordinator logs it for them; every request sits in one record.
- Coordinators reject, or prioritise and assign by trade. Emergencies go straight ahead.
- Other jobs over £500 wait for you.
- Contractors finish with a photo; the tenant confirms, or it closes after 5 days.
- Tenants get three emails. The dashboard should follow, texts could wait, ratings and finance are out.

What have I got wrong or missed?

**User (T-17):** That's right, except contractors must be able to sign in from their phones too. Let's wrap up there, I've got a meeting.

**Analyst:** Added as a must. We have enough for a useful draft, though security, performance and accessibility haven't been covered and 11 questions are still open. For your next step I'd suggest a discovery report for the budget discussion and an SRS for whoever builds it. Which would you like?

**User:** All of them, please. BRD, use cases and the traceability matrix as well.
