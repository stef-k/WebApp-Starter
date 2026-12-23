# Deciding what belongs in WebApp-Starter

Keep the first run simple on a personal computer and keep a small office
deployment manageable by one person. Preserve offline operation, portable
Windows and Linux packages, and a clear boundary between shared infrastructure
and application business rules.

## Three questions

Record a concrete answer to each question in the feature request.

1. **Who benefits?** Name unrelated applications that share the same need.
   Separate a reusable mechanism from the policy of one example.
2. **Can developers ignore it?** Describe what happens to an existing app
   that takes no action. Check configuration, upgrades, stored data, visible
   changes, network exposure and administrative duties.
3. **Does installation stay self-contained?** Identify new dependencies or
   services. An optional deployment recipe may use a host tool if ordinary
   applications still run without it.

If an answer is no, narrow the request and reassess it. Defer an unresolved
question with a concrete condition for reconsideration. Close requests that
do not fit after considering smaller alternatives.

## Is the benefit worth maintaining?

Compare the current implementation with the smallest useful change. Could
the app already do this in a few clear lines? Would an example or an operating
system facility solve the problem? Explain what repeated work or failure the
shared solution removes. Account for new APIs, data migrations, permissions,
failure handling, tests, documentation and recurring platform support.

Choose the least costly home that meets the need. Record the decision as
**core**, **optional**, **example or documentation**, **defer**, or **reject**.
Treat a distribution target as an optional deliverable with its own evidence
requirements. For accepted work, state the boundaries, observable outcomes,
important failures and verification in the issue. For rejection, give the
existing alternative and the reason for closing.

## Review the set together

Before scheduling implementation, check the combined effect on first run,
configuration, data recovery, packaging and ongoing support. Reuse existing
mechanisms and evidence where they apply. Sequence shared prerequisites once.
Reconsider individually useful features if the combined cost is excessive.
