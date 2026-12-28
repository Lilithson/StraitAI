# Academic assistant

**Off by default. Use synthetic data only for development and external testing.** A missing key or model leaves chat unavailable without affecting other dashboard functions. No Gemini call is made when opening a dashboard or reading chat history.

## Try it locally

Follow the [local setup](../README.md#local-setup) with a dedicated, disposable PostgreSQL database. Export settings in the process environment. Django does not automatically read a dotenv file.

```sh
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py collectstatic --noinput
python manage.py test assistant
python manage.py test
```

The assistant tests create their own synthetic fixtures, mock Gemini and exercise PostgreSQL concurrency. Run the full suite on a database user allowed to create an isolated test database. Use the normal app workflow to configure local synthetic accounts, group membership, profiles, offerings, assessments, mappings and grades. There is no assistant seeding step.

### Optional free-tier connectivity test

1. Review eligibility and data restrictions below. In [Google AI Studio](https://aistudio.google.com/apikey), use a dedicated **unbilled** project. Follow Google's [API key instructions](https://ai.google.dev/gemini-api/docs/api-key). Create a restricted Gemini API key and supply it only to the Django process through a private environment or secret store. Keep it out of source control, browser code, command history and logs.
2. Check [model pricing](https://ai.google.dev/gemini-api/docs/pricing) and [available models](https://ai.google.dev/gemini-api/docs/models) at setup time. Choose an available text model supporting generateContent, system instructions and JSON structured output with free input and output for that project and region. Put its bare model ID in AI_MODEL. If none qualify, leave the assistant off. Do not attach billing.
3. Check [project limits](https://ai.google.dev/gemini-api/docs/rate-limits) in AI Studio. Set the shared cap below the free daily request allowance, leaving headroom for other use. Per-minute, token and provider limits still apply. The app cannot determine billing status or guarantee free service for an arbitrary key or model.
4. In the isolated environment only, set AI_ENABLED=true and start Django with DJANGO_DEBUG=true on localhost. Sign in as an eligible adult test user. Open **Ask StraitAI**, select a synthetic offering, choose a suggestion and send it. Check the cited figures against the dashboard, then ask a follow-up. Verify one request per send and the daily counter. Use **New chat** to change scope. Open **Chat history** to revisit or delete a chat. Repeat with an instructor account and at least three synthetic recorded scores. Disable AI and remove the test key after the check.

| Setting | Default | Behavior |
| --- | --- | --- |
| AI_ENABLED | false | Explicit opt-in for provider calls |
| AI_PROVIDER | gemini | Only the Google Gen AI SDK adapter is configured |
| GEMINI_API_KEY | empty | Server-only key for the unbilled project |
| AI_MODEL | empty | Explicit model ID, no fallback |
| AI_DAILY_USER_LIMIT | 10 | Per account across both roles, maximum 1,000 |
| AI_GLOBAL_DAILY_LIMIT | 100 | Across the installation, maximum 10,000 |
| AI_MAX_OUTPUT_TOKENS | 1024 | Maximum 2,048 tokens per request |

Invalid or negative numeric settings become zero. Zero limits block use. These are local ceilings, independent of Google's actual allowance. The day resets at midnight Pacific time. Local input is limited to 1,200 characters, facts to 12,000 JSON bytes, the dialogue to six previous messages of at most 600 characters each and the SDK timeout to 15 seconds. Select a single offering for more than 12 courses or narrow a large question to a specific LO or PO. No streaming, automatic retries, automatic continuation, model fallback or tools are enabled.

## How answers are built

- Django session authentication, CSRF, role groups and current enrollment or instructor assignment determine access. A chat belongs to one account, role and fixed scope. The server rechecks that scope on history access and after generation. A changed authorization set can invalidate older chats. Their owner can still delete them while authorized for that role.
- Student facts use student_enrollments and student_scores with contribution breakdowns. Personal POs retain **all enrolled terms** as on the dashboard, even when only one course's contributing LOs are shown. Zero is recorded. No grade, no available inputs, partial coverage and an unmapped outcome have distinct meanings. An unentered grade does not prove a missed submission.
- Instructor facts use report_rosters and the same summarize_course calculation as the course report, with batched assessments and mappings. POs are offering-specific. Only aggregate coverage, mappings and averages are exported. Averages with fewer than three recorded results are withheld. A small group can still be identifiable.
- The assistant sends aliases, numeric results and relationships for the selected scope, with narrower selection for named outcomes and courses. Course descriptions, assessment titles, outcome descriptions, roster identities and database IDs are excluded from academic facts. The provider sees a filtered question and bounded recent dialogue. Free-form text can still contain personal information. Never enter names, identifiers or sensitive details.
- Gemini supplies plain-language interpretation as structured JSON with separate text and reference parts. The request schema limits reference keys to the current facts. StraitAI checks them again and inserts report figures and labels locally. Sequential list markers become bullets. Short identifiers must match exactly one fact in scope. A percentage immediately after a citation in parentheses or after a colon must exactly match that fact’s visible score or average. Django removes the repeated figure before saving. Unknown citations, other unreferenced digits, incomplete replies and oversized responses are rejected. Check advice against official reports. The model can still misinterpret relationships or make unsupported statements in words. It has no database access, executable tools or grade-writing path.
- The additive assistant migration creates Conversation, Message and Attempt. Messages retain chat text and only cited display values, so a past answer can become stale. New answers use fresh facts. Deleting a conversation removes its messages. Attempts retain account, UUID, timestamp and pending status separately so deletion cannot reset usage. Account deletion clears the attempt's account link.
- A short PostgreSQL advisory transaction lock serializes the final limit check and attempt insertion before the network call. Failed calls consume allowance. Replayed request IDs are rejected. A per-account pending check expires after two minutes if a worker dies. Conversation and message history are paginated. The two synchronous web workers can still be occupied by slow responses.

## Diagnose reply verification failures

Reproduce the question against synthetic results using the same model and role. In the Django application logs, look for `Academic assistant reply rejected`. The warning records only the role and a reason code, such as `invalid_structure`, `unknown_reference`, `ambiguous_reference`, `score_mismatch` or `unverified_number`. It omits question and reply text, identifiers, grades and credentials. Check structured-output support for the configured model if the provider refuses the request.

## Privacy and activation review

Google's [Gemini API terms](https://ai.google.dev/gemini-api/terms) prohibit submitting personal, confidential or sensitive information to unpaid services. Inputs and outputs may be used to improve Google's products and reviewed by people. Review current age, professional use and [region](https://ai.google.dev/gemini-api/docs/available-regions) restrictions. The terms reviewed require adult use and paid service for clients serving users in the EEA, Switzerland or the UK. Keep this free-tier integration disabled wherever those restrictions apply.

**Do not enable real-record transmission on the basis of name removal.** Grades, rare combinations of results, small groups and chat text can identify people. Redaction of common contact patterns and matching account identifiers is best effort. Institutional approval cannot override provider terms. Keep AI disabled unless the institution has explicitly authorized the data flow and verified that the use and every category of transmitted data are permitted. If the data is personal, sensitive or confidential, the unpaid service is unsuitable.

Before any activation, require institutional privacy and security review covering lawful basis, age and regional eligibility, notice, data minimization, re-identification, provider processing and retention, cross-border transfers, local chat and attempt retention, backups, deletion and incident response. Disable request-body and SDK debug logging. Local deletion does not remove data already processed externally. Verify unbilled project status, available quota, key restrictions and rotation, response quality and rollback by disabling AI. The normal migration and static collection steps are sufficient. Deployment settings and production secrets are unchanged.
