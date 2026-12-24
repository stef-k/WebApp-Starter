# Feature admission decisions for v0.2.1

Reviewed [30abe91](https://github.com/stef-k/WebApp-Starter/tree/30abe912e783f32f95d30ae2a1808ea65eb01ca4) against the [admission policy](feature-admission.md). This records scope decisions. The linked issues hold the live contracts.

> **Historical review.** Three holds below have since been resolved.
> [#10](https://github.com/stef-k/WebApp-Starter/issues/10) was implemented with
> opt-in collection, [#19](https://github.com/stef-k/WebApp-Starter/issues/19)
> added hosted Ubuntu ARM64 qualification, and
> [#16](https://github.com/stef-k/WebApp-Starter/issues/16) closed as unplanned.
> See the [guide index](../docs/index.md) for the current feature set.

## Combined cost and order

Of sixteen proposals, five justify runtime work. Five can be delivered through examples or deployment guides. Three need more evidence and three are closed as not planned.

1. **P1 presentation.** Start with #22 so subsequent views inherit a shared layout.
2. **P1 accounts.** Establish the minimal account upgrade in #8, then add generic access scopes in #7. Verify existing stores, backups and unchanged login behavior together.
3. **P2 application features.** Reuse the account upgrade for #9. Keep #13 independent of accounts and reuse the inventory export policy.
4. **Deployment guides.** Share one host setup across P1 startup (#20), backups (#18) and HTTPS (#21), then document P2 diagnostics (#15).
5. **P3 example.** Demonstrate #17 in documentation. Keep business history out of the default schema.

The plan adds no compulsory services, background processes or release platforms. Under required login, only the exact bundled UI assets needed by anonymous pages become public. Keep app files protected. Budget for Bootstrap updates and account upgrades while keeping personal installations independent of office setup.

## Individual decisions

These needs recur across domains and can avoid new installation requirements. A pass on all three questions still requires a worthwhile reduction in recurring work.

### [#22 Adopt locally bundled Bootstrap 5 across every shipped view and example](https://github.com/stef-k/WebApp-Starter/issues/22)

**Replaceable default · P1.** Inventories, directories and booking apps share navigation, feedback and forms. Migrate the static home, core pages and inventory example together. Inherited layouts change visually. Preserve app overrides and existing template blocks. Pin compiled assets locally, document updates and verify offline rendering in both packages.

### [#7 Assign application-defined access scopes to named accounts](https://github.com/stef-k/WebApp-Starter/issues/7)

**Optional · P1.** Optionality — Conditional → pass with separate namespace. Warehouses and school classes need the same membership check. The app-owned tables in README.md remain appropriate for per-record policy. A small checkbox list avoids duplicate assignment screens. Keep core/config.py’s existing app.settings namespace untouched. The main cost is revocation and upgrades. Share the account upgrade work with #8.

### [#8 Add private administrator notes to named accounts](https://github.com/stef-k/WebApp-Starter/issues/8)

**Core · P1.** Clubs and office teams need private context for an account. core/accounts.py currently shares a public projection between session and administration. Keep notes in the authorized editor only. This small field is the first use of a transactional upgrade from schema v1, shared with #7 and #9.

### [#9 Support optional display names for named accounts](https://github.com/stef-k/WebApp-Starter/issues/9)

**Optional · P2.** School and office directories need recognizable Unicode names because core/accounts.py limits logins to ASCII. One optional field and a fallback suffice. Both the shared and inventory base templates display usernames. Reuse #8’s upgrade path and keep identity unchanged.

### [#10 Show the last successful sign-in for named accounts](https://github.com/stef-k/WebApp-Starter/issues/10)

**Defer · Hold.** Optionality — Fail as proposed. Clubs and office administrators might review dormant accounts. core/accounts.py currently authenticates with a read. Automatic tracking adds stored activity and a database write to every successful login. Revisit for a concrete inactivity review need with opt-in collection, a failure policy and an update limited to the same enabled ID and revision. Keep login independent of tracking meanwhile.

### [#11 Allow a local organization logo on shared application pages](https://github.com/stef-k/WebApp-Starter/issues/11)

**Reject · Close.** Schools and shops can already brand their app through the app-first template loader in core/bootstrap.py and packaged assets. A replaceable public image from the private data directory adds file validation and a login exception in core/security.py. Use a packaged inline logo on private login pages. Revisit if deployments need logo swaps without rebuilding.

### [#12 Reuse inventory pagination across application lists](https://github.com/stef-k/WebApp-Starter/issues/12)

**Reject · Close.** Catalogs and staff directories paginate, but examples/inventory/app/logic.py already shows the page count, clamp and offset in three expressions. The query and UI stay app-specific. Reuse that example. Revisit when another real consumer duplicates substantial behavior.

### [#13 Provide an optional CSV export helper for data interchange](https://github.com/stef-k/WebApp-Starter/issues/13)

**Optional · P2.** Inventory reconciliation and contact interchange need text files. A standard-library writer can share the bounds and explicit column selection of core/excel.py. Reuse the inventory export query and permission checks. The main cost is documenting literal data and rejected strings.

### [#14 Expose an opt-in HTTP liveness endpoint](https://github.com/stef-k/WebApp-Starter/issues/14)

**Reject · Close.** Booking and inventory hosts need liveness checks. A reserved public URL would add a special case to the login guard in core/security.py. For the shipped apps, check the expected home response or login redirect in #20. Revisit if a concrete monitor requires a fixed unauthenticated response.

### [#15 Document bounded diagnostics for unattended Windows and Linux hosts](https://github.com/stef-k/WebApp-Starter/issues/15)

**Documentation · P2.** Unattended booking and catalog hosts need bounded diagnostics. main.py and core/server.py already print startup and failure information. Try host-managed capture with #20 before adding settings and handlers. Avoid claiming arbitrary exception text is sanitized. Reassess a narrow built-in handler only if host capture proves inadequate.

### [#16 Offer a read-only maintenance mode for business data](https://github.com/stef-k/WebApp-Starter/issues/16)

**Defer · Hold.** Ledgers and catalogs might need a live read window. core/database.py write contexts exclude startup migrations and other stores. A switch could suggest a broader freeze than it delivers. Use online backups or stop writers for coordinated work. Revisit with a real live-read requirement and explicit boundaries for authorized writes, migrations, accounts and custom storage.

### [#17 Demonstrate transactional audit history in an application-owned example](https://github.com/stef-k/WebApp-Starter/issues/17)

**Example · P3.** Equipment changes and work orders need attribution, but event policy belongs to each app. examples/inventory/app/logic.py already owns transactions and checks revisions. A worked example can show atomic recording without permanent history tables, a core API or an extra screen.

### [#18 Schedule verified backups with Windows and Linux system tools](https://github.com/stef-k/WebApp-Starter/issues/18)

**Documentation · P1.** Office catalogs and membership registers need recoverable backups. main.py already snapshots enabled stores sequentially. Native schedulers remove the need for an app scheduler. Reuse tests/smoke_accounts.py restore evidence and verify scheduling and partial failure handling on both operating systems.

### [#19 Distribute native Linux ARM64 packages for Raspberry Pi hosts](https://github.com/stef-k/WebApp-Starter/issues/19)

**Defer · Hold.** Inventory and booking appliances benefit from a Pi package. scripts/build.py already names native archives by architecture. scripts/prepare_release.py requires four x86 archives and quality.yml names artifacts by OS. Revisit when a repeatable native builder, supported OS baseline and real Pi for ongoing qualification are identified. Then distinguish architecture in CI and verify checksums and both packages. No current ARM support claim.

### [#20 Provide reusable unattended startup examples for office hosts](https://github.com/stef-k/WebApp-Starter/issues/20)

**Documentation · P1.** Always-on catalogs and booking apps can use the existing non-interactive CLI in main.py. Expand the README service guidance into two native recipes. Share identity and path instructions with #18 and #15. Avoid a wrapper service, installer and extra monitoring endpoint.

### [#21 Provide a tested HTTPS deployment example for private LAN access](https://github.com/stef-k/WebApp-Starter/issues/21)

**Documentation · P1.** Authenticated inventory and directory deployments need private LAN transport. core/server.py serves HTTP and core/security.py throttles the immediate peer. One optional same-host proxy recipe preserves the local default. Document the shared login throttle and verify browser behavior without adding proxy trust settings.
