# Inheritance from parent workspaces — rules and version pins

Reference for `fcode-core-concepts`. What a workspace inherits through `parentTeams` and the resolution order are in `SKILL.md`; this file has the rules: inherited resources are read-only, overriding variables, locales and dependencies, inherited secrets, inherited settings, and pinning a parent to one of its workspace versions (a tag or the `stable` alias).

- **Read, call, and import inherited resources freely** — an inherited module
  imports exactly like an owned one, and a child's code can depend on a parent's
  process — but they are **read-only where they're inherited**: never modify,
  delete, or reschedule them, not by editing files, not through the MCP tools.
  Edit them in the workspace that owns them.
- **Variables, locales, and dependencies are overridden by redefining locally**:
  a key in the child's `variables.env`, `i18n/<locale>.yaml`, or
  `dependencies/package.json` / `requirements.txt` wins over the parent's — key
  by key, and package by package for dependencies, where the child's specifier
  *replaces* the parent's because two versions of one package can't be installed
  side by side. Deleting the override brings the parent's back. Processes and
  modules have no override — change them in the owner.
- **Only a parent's *installed* dependencies inherit.** A manifest change the
  parent saved but hasn't installed doesn't reach its children; once installed,
  the child picks it up on its next execution, with nothing to install there.
  A package a parent already provides doesn't need declaring in the child.
- **Don't re-create a parent's variables in a child.** They already resolve
  there. This is why a `deploy-{installationId}` workspace carries only the
  values specific to that customer, while shared defaults and credentials stay
  in `prod-{appId}` / `base-app`. In the web UI inherited variables carry an
  inherited badge and offer **Override here**.
- **Secrets inherit too, and their real values reach the sandbox.** A process in
  a child workspace reads a parent's secret at execution time. They stay masked
  everywhere else (`null` over GraphQL, `******` over REST, `********` in the
  CLI's inherited file), so process code is the only place a value is readable —
  treat code in a child workspace as trusted with its parents' credentials.
  Local runs get the placeholder — put real values in `variables.local.env`.
- **A workspace version never publishes inherited resources** — only owned ones
  get the tag (see `versioning.md`).
- **Eight settings inherit too** — timezone, parameters validation, error
  handler, `webhookAuth`, primary locale, required locales, agent description
  and Available in Factorial One — each only when the workspace doesn't set (or clear) it
  itself. So an installation workspace gets its App's webhook auth and error
  handler without repeating them. States, `null` and `settings.inherited.json`
  are in `fcode-cli`.

### Pinning a parent to one of its versions

Each parent link carries an optional **version pin**: a tag, or an alias such as
`stable`, of one of that parent's workspace versions. Without one the parent
resolves **live** — its current code, which is the behaviour above. With one,
that parent contributes **the release, not its working copy**:

- **Only what that version published, with that version's content.** A process
  or module the parent added after cutting the release is simply not there, and
  resolution falls through to the next parent as if the pinned one didn't have
  it. The parent can keep editing — and keep publishing — without moving what
  the child runs.
- **An alias pin follows the alias.** Pin a child to `stable` and re-pointing
  `stable` in the parent moves every child pinned to it, in one operation. This
  is how a base app rolls a fix out to its installations.
- **Dependencies follow the pin too** — the child installs the packages the
  pinned release was cut with, not the ones the parent installs today.
- **So do the parent's exposure and four versioned settings** — each
  process's `factorial` block, and the primary locale, error handler, agent
  description and Available in Factorial One are the values that version
  published (`versioning.md`). **Variables and the other settings always
  resolve live**, pin or no pin.
- **The child cannot pick a version of an inherited resource.** The pin decides
  it. In the web UI an inherited process, module or locale shows its version
  read-only (the pinned tag, or *Live*) and has no Versions tab; publishing and
  aliasing a resource belongs to the workspace that owns it.

The pin is set per parent in the web UI (team settings → **Details** → parent
teams) or in the workspace's `settings.json`; the field reference is in
`fcode-cli`. Don't add or change a pin unless explicitly asked — it decides
which release a workspace runs.

On-disk layout, gitignoring, and push/pull behaviour of inherited resources are
in `fcode-cli`.
