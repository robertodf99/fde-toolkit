# Mail Guard

A Gmail pre-send reviewer for Chrome stable on macOS and Linux. It intercepts
the main Send button and Cmd/Ctrl+Enter in a compose or inline reply, checks fast
rules, then asks Claude Code for concrete defects. A clean result sends the email
automatically. Flags or a failed check show **Edit** and **Send anyway**.

The agent **sends draft content to Anthropic through your Claude Code login**.
It needs no API key. Turn it off with `"agent": false` if you want local rules
only; every send then requires a decision in the dialog.

## Requirements and installation

- Chrome stable, Python 3.9+, and a signed-in `claude` CLI on PATH.
- A stable checkout of this repository, kept at the same path while installed.
- Node 22+ for the development checks; there are no npm or Python dependencies.

From the repository root, preview the exact files first:

```sh
bash packages/mail-guard/install.sh
```

After reviewing and approving the changes:

```sh
bash packages/mail-guard/install.sh --yes
```

In `chrome://extensions`, enable Developer mode, choose **Load unpacked**, and
select `packages/mail-guard/extension` from the stable checkout. Its committed
public key gives it the fixed ID `onllaodglemkdecahgpbojlpoppfoonb`. Reload Gmail.
No Web Store publication is needed.

The installer finds absolute Python and Claude paths, creates an executable host
launcher and a native messaging manifest, and creates config only when absent:

| File | Location |
|---|---|
| Config | `~/.config/mail-guard/config.json` |
| Launcher and ownership record | `~/.local/share/mail-guard/` |
| Chrome manifest, macOS | `~/Library/Application Support/Google/Chrome/NativeMessagingHosts/com.fde_toolkit.mail_guard.json` |
| Chrome manifest, Linux | `~/.config/google-chrome/NativeMessagingHosts/com.fde_toolkit.mail_guard.json` |

It refuses foreign or edited host files and symlinked destination parents.
Existing config is preserved. Writes are atomic and checked against their previous
contents; ownership is saved before creation to support recovery after interruption.
No original file is replaced, so no backup restoration is needed.

## Usage

Check for **Mail Guard active** next to the compose controls. Click the main
Send button, press Enter/Space while it has focus, or press Cmd/Ctrl+Enter
anywhere inside the compose, including Subject and To/Cc/Bcc fields.
**Checking…** means the send has been intercepted; repeated sends on that compose
are swallowed while pending. Both keydown and keyup are intercepted.

Only a response with no flags and an agent OK can auto-send. Rule hits always
show the dialog; the agent can only add flags. **Edit** leaves the draft unsent
and focuses the editor. **Send anyway** replays one Send gesture. Editing the
draft while a check runs forces a new decision rather than sending an unchecked
revision. Escape selects Edit; Tab cycles the two choices.

If the compose is still open about three seconds after auto-send or Send anyway,
the badge says **“Gmail didn't accept the automatic send — press Send again”**.
The next manual Send gesture goes straight to Gmail once, without another check,
only if the draft still matches what was reviewed or confirmed. This permission
expires after 60 seconds. Changed or unreadable drafts and expired retries follow
the normal review flow. Following attempts are reviewed normally. A new review
cancels the previous attempt's timer.

A missing/crashed helper, invalid response, unreadable draft, disabled agent, or
timeout also shows the dialog. The helper limits Claude to 12 seconds (config can
lower that); the extension gives the full check 15 seconds. Failure never silently
approves or denies a send: the user retains the decision. This follows the
[playbook's control principle](../../PLAYBOOK.md#working-as-an-fde), with the
dialog serving the same purpose as the normal approval prompt for terminal hooks.

## Configuration and rules

Edit `~/.config/mail-guard/config.json`. Changes apply on the next send. The
installer never overwrites it. Defaults are:

```json
{
  "claude": "/absolute/path/to/claude",
  "model": "haiku",
  "timeout_seconds": 12,
  "agent": true,
  "rules": {}
}
```

All rules are enabled by default. Comparisons ignore case and accents; quoted
`.gmail_quote`/`blockquote` HTML and lines starting with `>` are excluded.

| Rule | Looks for |
|---|---|
| `subject-in-body` | Opening Subject:/Asunto: or a first line equal to the subject |
| `ai-preamble` | Opening/closing drafting phrases such as “Here's a draft” or “I hope this helps” |
| `unrendered-markdown` | Literal bold markers, headings, code fences or Markdown links |
| `placeholder` | `[Name]`, `{{…}}`, `<insert …>`, TODO/TBD/XXX |
| `greeting-mismatch` | A greeting name absent from To/Cc; generic greetings and no recipients are skipped |
| `missing-attachment` | Attached/attachment/adjunto/enclosed without an attachment name |
| `duplicate-signature` | Repeated sign-off/name or multiple signature blocks |

Disable any rule with `"enabled": false`. `phrases` extends defaults for
`ai-preamble`, `missing-attachment`, and `placeholder`, for example:

```json
{
  "rules": {
    "greeting-mismatch": {"enabled": false},
    "ai-preamble": {"phrases": ["Draft for your review:"]},
    "missing-attachment": {"phrases": ["bundled file"]},
    "placeholder": {"phrases": ["FILLME"]}
  }
}
```

## Privacy and boundaries

Draft subject, recipients, text, HTML and attachment **names** go over Chrome
native messaging to the local helper. Only normalized text (up to 20,000
characters), subject, recipients, names and rule IDs go to Claude, through stdin.
HTML stays local. Attachment contents are never read.

There is no draft storage, extension storage or body logging. The helper keeps
bodies and Claude output in memory; stderr contains only known rule IDs, agent
status and timing. Claude runs in an empty temporary working directory with no
tools, no MCP servers, restricted settings, replaced system prompt and session
persistence disabled. On timeout its process group is killed. Prompt injection
can still affect flag quality, but it cannot grant tools or dismiss rule hits.

The prompt asks for concrete defects only, not style, tone, length or calls to
action. False positives and missed defects remain possible. A local smoke test
with a made-up draft completed in about 4.3 seconds but returned two flags; it
does not establish review quality. Use Edit or Send anyway as appropriate.

## Checks

From the repository root:

```sh
make mail-guard-test
make mail-guard-test-install
```

Tests use generic fixtures and a fake Claude executable. CI never calls the real
service or installs into a real HOME. Python tests cover rules, framing, strict
responses, failures and process-group timeout. Node tests cover decisions, pending
and bypass state, worker failure/deadline and the extension ID.

Optional real Chrome DOM checks (no Gmail account, disposable profile):

```sh
MAIL_GUARD_CHROME='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
  make -C packages/mail-guard test-browser
```

On Linux set `MAIL_GUARD_CHROME` to the Chrome stable executable. This covers
synthetic compose/reply DOM and captures a generic dialog screenshot in the
temporary directory. It does not prove that Gmail's current handlers accept the
replayed Send gesture.

Before relying on Mail Guard, use a test Gmail account and drafts to yourself:

1. Load the extension, approve the helper install, reload Gmail and check the badge.
2. Send a clean email; confirm one copy in Sent.
3. Begin a draft with “Here's a draft:” and `**bold**`; verify the flags and Edit.
4. Choose Send anyway; confirm one copy in Sent.
5. Repeat with Cmd/Ctrl+Enter from the body, Subject and recipient fields, and
   Enter/Space with Send focused; check both a new compose and an inline reply.
6. Remove the helper; verify Send shows the unavailable dialog.
7. Point config at a test stub that sleeps; verify a timeout dialog at about 15 seconds.
8. If Gmail ignores a replay, verify the notice appears after about three seconds
   and that the next manual Send goes through without another review.
9. Confirm Gmail's Undo send still works.

## Removal

Preview, then apply only after approval:

```sh
bash packages/mail-guard/install.sh --uninstall
bash packages/mail-guard/install.sh --uninstall --yes
```

Only unchanged owned files are removed. Edited files and their ownership records
are preserved and reported; pre-existing config is never claimed. Remove the
extension in `chrome://extensions` and reload Gmail. Keep the checkout until the
helper is removed.

## Limitations

Gmail's DOM and synthetic event handling are unsupported internal interfaces.
Selectors live in one table in `extension/content.js`. A detected send whose
draft cannot be read shows the dialog. A completely unrecognized Send button
can escape interception; the badge cannot guarantee compatibility after a Gmail
change. Keep Gmail's Undo send enabled as the final safety net.

Keyboard interception depends on recognizing the compose and its Send button;
it covers compose fields and focused Send activation, not Gmail shortcuts outside
a compose. The three-second notice is an open-compose heuristic, not a delivery
acknowledgement. Slow Gmail processing can also leave a compose open; check whether
the email was sent before retrying to avoid a duplicate.

Live Gmail compose/reply, Sent copy counts and Undo send still require the manual
check above. The package does not cover scheduled send, confidential mode,
attachment contents, other browsers, mobile/desktop mail clients, Windows,
options/popup pages, or Web Store releases. Multiple simultaneous dialogs can
appear for separate composes; review each before sending.
