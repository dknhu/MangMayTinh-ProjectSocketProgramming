# Desktop GUI — Issue #14

## Baseline and architecture (before implementation)

Based on reviewed integration `origin/main` at `0d44541`, not the archived
Member 3 GUI. Issues #9/#10 describe integration and LAN evidence; their old
UIActions/GUI APIs do not exist in this baseline.

One Application owns ChatService, DiscoveryService/LocalDiscovery,
FileTransferManager and one unbounded events queue. The Tk frontend is the
only consumer; there is no hidden Console or second protocol. A single ordered
command worker performs startup, selection, sends, status changes and shutdown.
Tk drains results/events in bounded batches using after; workers never touch Tk.

### Production contracts

* Identity: IPv4:TCP_port; name is display-only. Discovery snapshots contain
  peer_id, name, ip, tcp_port, status (online/away), monotonic last_seen.
  peer_upsert carries peer; peer_removed carries peer_id. Heartbeats every 3s,
  expiry after 10s. LocalDiscovery uses loopback multicast, not fake peers.
* select_peer(id) returns and publishes a conversation, resets backend unread,
  opens TCP asynchronously, and returns previous_unread. send_message(id,text)
  validates Unicode/64KiB and queues a pending message; acceptance is not delivery.
  leave_chat(id) closes sessions but retains history. get_conversation(id) is a
  locked snapshot. Each peer retains at most 500 messages.
* conversation: peer_id, revision, unread, messages. Message id is monotonically
  increasing **within a peer**, text, outgoing, optional sender; outgoing state
  pending/sent/failed. Incoming state defaults to sent. No timestamps/read receipts.
  sent means socket write succeeded, not read or application delivery acknowledgement.
* connection_opened/closed carry peer_id/name; operation_failed carries error;
  status_changed carries status; debug carries timestamp/message/monotonic.
* send_file(peer,path) returns UUID immediately. cancel_transfer(UUID) returns
  bool. active_transfer_ids is a tuple. transfer_started/progress/completed/
  failed/cancelled include transfer_id, peer_id, direction (send/receive), filename,
  total_bytes, bytes_done, percent. stage is preparing/transferring/
  awaiting_confirmation. Completion includes sha256 and path (receive) or saved_as
  (send), optionally warning. 100% progress is NOT completion; sender waits FILE_OK.
* Application.start starts listener before discovery, shuts down on startup error.
  Application.shutdown attempts all three stops; errors are aggregated. File
  stop cancels and joins. These operations must not run on the Tk thread.

### UI state and compatibility plan

Composer is created once per running session. Network updates never write to it.
Drafts store text, insertion index, selection and scroll per endpoint. Send captures
endpoint/text plus edit generation; acceptance clears only the unchanged draft.
Snapshots with old/equal revisions are ignored; unread is never counted in UI.
Offline peers remain available for history/drafts. History canvas preserves scroll
anchor when reading older messages and displays a new-message affordance.

Protocol v1 allows only OPEN/MSG/FILE/FILE_OK/ERROR/BYE. Legacy chat receivers
reject every other type and also reject a second OPEN. OPEN is one-way, with no
capability acknowledgement. Therefore merely adding TYPING is unsafe. The core
GUI keeps remote typing inactive. A separate protocol follow-up must negotiate
an optional OPEN capability and a capability acknowledgement **only when the
initiator advertised support**, gate all typing frames per actual socket, and
cover simultaneous-session replacement and legacy peers. Never infer capability
from discovery name/version or send draft contents. Follow-up signals expire in
3s, refresh at most once/second, stop on empty/send/switch/leave; they must never
enter history/unread/presence. No fake typing animation is enabled.

## Implemented frontend

`lanchat_gui.py` / `run_gui.bat` launch the optional frontend. `src/gui_model.py`
contains configuration, immutable captured settings, drafts/revisions, UI-only
preferences and the ordered command worker. `src/gui.py` implements startup,
peers, conversations, composer, files, errors and lifecycle. `src/gui_widgets.py`
contains theme tokens, the rounded history canvas, restrained four-color ombre
accent and a dormant three-dot component. No production backend files changed.

Segoe UI follows Tk/system scaling. Both themes use contrasting text and textual
status labels; hue is never the only indication. Buttons provide hover/focus
feedback. There is no continual animation/render loop. The composer widget is
stable throughout a session; only explicit selection, manual recovery or accepted
unchanged send updates its content. A queued Tk Modified event is flushed before
capturing the send generation, avoiding false edits between capture/acceptance.

History redraws for changed messages/geometry/theme, not heartbeat timestamps;
older scrolling retains its first visible message ID and offset. Evicted anchor
IDs fall back to the oldest retained message. No invented dates or timestamps.
Failed recovery never silently resends. A lost acknowledgement may leave a remote
copy, so the recovery notice explicitly warns about duplicates.

### CLI parity

| Function | GUI path |
| --- | --- |
| LAN broadcast / Local multicast discovery | Startup mode and advanced UDP/broadcast |
| Endpoint selection, same-name peers | Sidebar shows IPv4:TCP_port; search |
| Online/away, auto-online after accepted message | Sidebar status; same CLI behavior |
| Independent conversations, history cap 500 | Backend snapshots and per-peer drafts |
| Unicode, unread/reset, pending/sent/failed | ChatService IDs/revisions; backend unread |
| Files both directions / SHA-256 / FILE_OK | Production FileTransferManager; compact file table |
| Cancel active file | Existing cancel_transfer; disabled for terminal states |
| Leave conversation / reconnect | Rời chat; select/send reconnects through backend |
| Configuration/debug/downloads/rate | Startup Advanced, runtime help, downloads folder |
| Clean exit / active transfers | Background shutdown; continue-or-stop confirmation |

## Verification and remaining manual checks

Commands (from repository root):

```powershell
python -B -X utf8 -m unittest discover -s tests -v
git diff --check
python -B -X utf8 tests/gui_walkthrough.py
```

On this Windows environment `python` is a broken Windows Store alias. Tests used
the same arguments with executable
`C:/Users/Lenovo/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe`.
The first sandbox run could not exercise networking; the first unrestricted run
had one missing prompt_toolkit dependency. After installing the repo's existing
requirements, the unchanged baseline passed **78 tests in 30.139 seconds**.
No CLI dependency version requirement was changed.

Final full suite: **89 tests passed in 79.800 seconds**, no skips. Full outputs:
`gui-evidence/baseline-tests.log` and `gui-evidence/final-tests.log`. The final
run includes real discovery expiry/reconnect, GUI file cancellation and active
transfer shutdown, plus minimum-size Send visibility and FILE_OK state rendering.

`tests/test_gui.py` uses real Tk widgets and production LocalDiscovery, ChatService,
FileTransferManager and Application; no in-memory message relay. GUI/CLI tests
use the real Console command handler/queue consumer on the other production
Application. Existing `test_cli_processes.py` additionally exercises separate CLI
processes with real UDP timing, chat/file overlap and SHA-256 checks. GUI tests
skip explicitly on machines without a Tk display; a skip is not evidence of GUI
verification. Popup responses alone are stubbed in the active-transfer exit test.

Screenshots in `gui-evidence/` show a real two-peer TCP walkthrough, not seeded
history. Windows visual inspection covered the startup screen, Light/Dark colors,
Unicode rendering, preserved draft after a theme click, file panel and Send button
visibility. Automated layout checks also cover minimum window dimensions.

**PENDING:** physical two-machine LAN/Windows Firewall validation, real Vietnamese
IME preedit/composition with the user's installed input method, screen-reader
usability (Tk Canvas history has limited native accessibility), a full narrated
video, and a human resize/keyboard/scroll walkthrough at multiple DPI scales.
Automated Unicode insertion does not prove IME preedit correctness. No physical
LAN or IME result is claimed. Native OS file dialogs/title bars follow OS theme;
application content follows the selected theme. Downloads folder opening uses
Windows `os.startfile`; Windows is the supported desktop target.

## Separate typing follow-up (not implemented)

Do this in a separate branch/commit after reviewing the core GUI:

1. Extend OPEN with an optional bounded capability list, ignored by legacy peers.
2. Updated receiver sends a new capability acknowledgement only after seeing the
   initiator opt in. Updated initiator must wait for acknowledgement before typing.
   Do not send a second OPEN to old chat receivers. Gate by socket, not endpoint
   cache, including simultaneous-connect handover and reconnects.
3. Add strictly validated boolean typing frames, no text. Throttle true updates
   to once/second, send false on empty/send/leave/switch, expire after 3 seconds.
4. Route ephemeral events to TypingDots.signal/stop; never touch unread, history,
   presence or the composer. Reduced motion renders static dots until expiration.
5. Test updated↔updated, updated↔unmodified CLI/legacy in both initiating
   directions, unsupported/malformed frames, retirement, timeout, shutdown and
   traffic bounds before enabling the feature. No protocol change is shipped here.

## Focused visual polish

The subsequent presentation pass keeps the sidebar/conversation/composer layout,
all backend services and event/state handling. Bubbles have consistent 18px
corners, increased padding/group spacing and a small indigo/violet/pink/peach
ribbon outside the text area. Secondary text uses larger type and a darker Light
theme tone. Selected, hover, keyboard focus and disabled states remain textual
and high contrast. The composer retains the same Text instance and uses two
visible lines with balanced attachment/send controls; longer drafts still scroll.

File transfers use two-line rows (direction/name + peer; state/percent + sizes).
Columns fit the available width with no horizontal scrollbar. Full exact byte
counts, paths, SHA-256 and errors remain in the existing details dialog; errors
also remain inline. No new transfer state or networking behavior was introduced.
The dormant typing component stays unshown and receives no synthetic signals.

New regression checks cover long peer names at 860×620, visible header actions,
usable history with the file panel expanded, columns fitting their viewport,
Tab skipping disabled Send, text contrast >=4.5:1, and draft/cursor/selection/focus
preservation during a real incoming binary transfer followed by theme switching.
All existing tests are retained. The full suite passed **91 tests in 86.021
seconds**, no skips, using the exact unittest command documented above;
`git diff --check` passed. Final output is in `gui-evidence/polish-tests.log`.

The user reported successful manual Light/Dark, two-way chat and file-transfer
checks **before this polish**. Existing light.jpg/dark.jpg are pre-polish images.
Post-polish screenshot inspection is PENDING: both desktop tools returned a
window-owner/handle error for the running Python GUI after refreshing inventory.
Physical LAN, real Windows IME composition and multiple-DPI human checks remain
pending; automated Unicode tests do not replace them.

The previously reviewed minor new-message badge behavior (scrolling manually to
the bottom does not clear it until the jump button or another snapshot update)
is unchanged by this presentation-only pass.
