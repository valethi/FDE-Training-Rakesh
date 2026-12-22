# Domain Lenses

Prompts for topics that a sector or project type often raises and stakeholders often forget to mention. Everything here is something to **ask about**, never something to record by default. Laws vary by country and change: name them as a question and suggest that the organisation's legal or compliance team confirms.

## Contents
- Part A: Sectors
- Part B: Project types
- Part C: Unfamiliar domains

## Part A: Sectors

| Sector | Often missed | Regulation to ask about |
|---|---|---|
| Healthcare | Consent, clinical safety, emergency access to records, patient identity matching, proxy access for carers | Health privacy law (such as HIPAA in the US), medical device rules |
| Banking and insurance | Segregation of duties, reversals and corrections, fraud signals, reconciliation, evidence for disputes | KYC/AML, PCI DSS for card data, conduct and reporting rules |
| Retail and e-commerce | Returns, partial fulfilment, stock accuracy, promotions that overlap, seasonal peaks | Consumer rights, PCI DSS, marketing consent |
| Manufacturing | Shop-floor conditions, shift handover, downtime, batch traceability, quality holds | Safety and quality standards, product traceability |
| Logistics and field service | Poor signal and offline work, proof of delivery, rescheduling, failed visits, subcontractors | Driver hours, safety rules, location tracking of staff |
| Education | Guardians, term calendars, safeguarding, accommodations, year-end rollover | Children's and student data protection |
| Public sector | Equal access, assisted and offline channels, appeals, transparency, records retention | Accessibility, procurement, freedom of information |
| Property and facilities | Emergencies out of hours, access to premises, landlord and tenant duties, contractors | Housing safety and repair duties |
| Hospitality and events | Cancellations, no-shows, overbooking, walk-ins, group bookings | Consumer rights, food safety, licensing |
| HR and workforce | Manager changes, leavers, confidential cases, regional policy differences | Employment law, employee privacy |
| Professional services | Conflicts of interest, confidentiality between clients, time recording, write-offs | Professional body rules |
| Non-profit | Volunteers, restricted funds, donor preferences, low training time | Charity reporting, fundraising consent |
| Software and SaaS | Tenants and roles, trials, plan changes, cancellation, data export | Privacy law, security attestations customers ask for |

## Part B: Project types

**New product.** Who is the first user group? What do they do today instead? What must the first release prove?

**Replacing a system.** Which features are actually used? Which workarounds must go, and which rely on hidden rules? What data moves, how clean is it, and will both systems run in parallel? "Same as today" is not a requirement: ask what today does.

**Process automation.** How many cases follow the standard path? Who handles the exceptions? Where must a person stay in control? What evidence is kept of automatic decisions?

**Integration.** Which system is the source of truth for each item? What happens with duplicates, delays and failures? Who is alerted?

**Reporting and analytics.** What decision does each report support? Who defines each measure? How fresh must it be? Who may see which rows?

**AI-assisted feature.** What is the person deciding with the output? What does a wrong answer cost? When must a person review it? How will quality be judged, and on what examples? What data may it use? What happens when it is unsure?

**Mobile or field use.** Which devices, who owns them, what signal, what if the battery or connection fails halfway?

**Enhancement to an existing system.** What must not change? Who relies on current behaviour? How do existing records behave under the new rule?

**Buying a product.** Which needs are truly distinctive? Which process would you change to fit a standard product? What would rule a supplier out?

**Non-software change** (policy, process, organisation). Who must behave differently, what would stop them, and how will compliance be seen? Produce a BRD rather than an SRS.

## Part C: Unfamiliar domains

Say you want to learn how the work is done here, and then:

1. Ask for a walk-through of one real case.
2. Collect the terms they use and confirm the meaning of each important one.
3. Ask what an expert notices that a newcomer misses.
4. Ask what must never happen.
5. Ask who inspects or audits the work.
