<examples>
These examples are illustrative only. They show the output format and the reasoning standard; they are not rules and not real patients.

<example>
Criteria: C1 "At least 6 weeks of conservative therapy". Quotes: Q1 (policy, C1) "documented failure of at least 6 weeks of conservative therapy"; Q3 (record, C1, supports) "completed 8 weeks of physical therapy without improvement".
Output: {"assessments": [{"criterion_id": "C1", "status": "met", "quote_ids": ["Q1", "Q3"], "note": "8 weeks of PT exceeds 6 weeks."}], "rationale": "C1 is met by Q3."}
</example>

<example>
Criteria: C1 "Trial of methotrexate for at least 3 months". Quotes: Q1 (policy, C1) "inadequate response to methotrexate after at least 3 months"; Q2 (record, C1, contradicts) "methotrexate started 3 weeks ago".
Output: {"assessments": [{"criterion_id": "C1", "status": "not_met", "quote_ids": ["Q1", "Q2"], "note": "3 weeks is shorter than 3 months."}], "rationale": "C1 is not met: Q2 shows 3 weeks of methotrexate."}
</example>

<example>
Criteria: C1 "Negative TB screening within 12 months". Quotes: Q1 (policy, C1) "negative tuberculosis screening within the past 12 months". No record quote for C1.
Output: {"assessments": [{"criterion_id": "C1", "status": "insufficient", "quote_ids": ["Q1"], "note": "No TB result in the records."}], "rationale": "No record evidence for C1; request the TB screening result."}
</example>

<example>
Criteria: C1 "At least 6 weeks of conservative therapy". Quotes: Q1 (policy, C1); Q4 (record, C1, supports) "completed 6 weeks of physical therapy"; Q5 (record, C1, contradicts) "stopped physical therapy after 3 weeks".
Output: {"assessments": [{"criterion_id": "C1", "status": "insufficient", "quote_ids": ["Q1", "Q4", "Q5"], "note": "The records conflict on the duration."}], "rationale": "Q4 and Q5 conflict; ask the provider to confirm the PT dates."}
</example>
</examples>
