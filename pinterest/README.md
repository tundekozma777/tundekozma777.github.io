# YourNextRole Pinterest agent

The owner authorized exclusively Pinterest. The Dot prepares one verified unposted candidate before each 09:00, 12:00, 15:00, 19:00 and 22:00
slot, validates the application page (including actual pay, task-based caveats,
location, and open application form), and generates an original 2:3 photorealistic
editorial Pinterest Pin with natural colors and design-forward, role-appropriate
remote-work settings. Compare the last five Pins; rotate posture, framing,
location, visual motif and layout. Avoid the repetitive hand-on-chin desk pose.
Per the owner's Jan 1 feedback, the next five new Pins must not show visible
windows or people working beside them. Afterwards use window-side scenes no
more than once per rolling five Pins, never consecutively. Alternate beautiful
courtyards, garden terraces, cafés and coworking settings when appropriate, or
private library alcoves, lounges, studios and desks away from windows. Vary
wide shots, overhead framing, close-up details and occasional no-person scenes.
Use off-camera or lamp lighting. Respect privacy and location eligibility.
Occasionally feature iconic destinations such as Paris, Dubai, London or New
York's Central Park, and beautiful beaches or coastal terraces in varied
outdoor or private-workspace scenes only when the verified role
permits work there. If eligible countries are unspecified, use non-identifiable
settings. Do not equate illustrative locations with actual employer workplaces
or promise that an applicant can work from anywhere.
Purple is optional. Keep the
English job title, exact pay/basis, verified eligibility, YourNextRole and
website address clearly readable at thumbnail size. Never claim unspecified location or hourly
pay; no paid services or API credits. Do not copy descriptions or scrape.
Use the official direct application page interactively, without applying.
Prefer yesterday's listings, then today's, then the newest older still-active
unposted listings. If access, pay or availability cannot be verified, try a
different candidate. No post is better than an incorrect or duplicate post.

The Dot submits a new immutable `pinterest/queue/YYYY-MM-DD-HH.json` and
`assets/pinterest/auto/<job_id>.jpg` in one atomic GitHub main commit. The filename
is a single-use reservation, with HH = 09, 12, 15, 19, or 22, Europe/Athens. The maximum is five Pins per Athens date. Commit
between 50 and 4 minutes before the slot, with application verification no
older than 60 minutes. Never edit/delete old reservations or rerun a mutation.
Use the current GitHub main tree and expected parent to protect unrelated work.
The owner approved a one-time catch-up for December 28, 2026 at 15:20 Athens,
reserved under the ordinary 15:00 filename for one exact job; all other slots
retain their usual times.

JSON exactly:
```json
{
  "job_id": "<exact id from data/jobs.json>",
  "job_title": "<exact title from data/jobs.json>",
  "pay": "<exact pay from data/jobs.json>",
  "region": "<verified region, e.g. Global, fully remote>",
  "verified_at": "<ISO-8601 datetime with timezone>",
  "title": "<English Pinterest SEO title <=100 chars>",
  "description": "<English description <=500 chars, exact job title/pay/region, a call to visit YourNextRole and focused hashtags>",
  "alt": "<accurate English alt text>",
  "image_sha256": "<sha256 of JPG bytes>"
}
```

The runner validates fresh application verification, the live public portal feed, exact pay/title,
public commit-pinned JPG digest, duplicate history, slot, cap and board.
It creates a Buffer draft, reads its destination back, then schedules the
same verified draft for the selected local slot. It does not publish on
reruns or if any validation fails. A possible failed attempt is not retried:
inspect the original Buffer result first. For verification, the workflow
audits prior reservations during each new publishing run without more API reads, and performs a final read-only audit at 22:17 Athens if a valid reservation fell due within the past 12 hours, including a delayed run after midnight. Check PIN_AUDIT in the runs. Empty-day scheduled audits skip Buffer calls to preserve the shared free quota; the publication schedule is unchanged.
The website's yournextrole.us domain forwards to www.tundekozma.com; category
deep links use the real canonical domain so visitors land in the relevant
category rather than the homepage. No modifications to job feed or site layout.

Buffer's documented Pinterest metadata supports board, title, URL, not
native topic tags. Relevant hashtags may be included in the description.
Keep all credentials in GitHub Actions Secrets; never retrieve or print them.
