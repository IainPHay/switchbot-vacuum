# Experimental S20 support

This development branch contains S20 work in progress alongside the Combo
changes proposed in upstream PR #19. S20 is outside that PR's scope. This
branch is intended for review and testing rather than a stable release.

## Implemented

- Account discovery of the observed W1106000 model, battery and observed states.
- A saved-map camera using fresh storage credentials and cached room names.
- Start/resume, pause, return and suction through the account connection.
- Global mode, water and pass selectors; a matching Suction selector is staged.
- Saved room-plan settings and cleaning-order actions with readback checking.
- Staged carpet master/behaviour controls and a voice-volume slider.

Start and suction do not depend on public developer credentials. Start uses
fresh settings and resumes an existing paused task. Global setting updates
retain mode, suction, passes, water and unknown additional fields unless that
field was explicitly changed. Writes are not automatically resent after an
ambiguous result. These are unofficial cloud endpoints.

## Verification and limits

App captures and observed movement established vacuuming, pause, resume,
returning and charging states. The saved map, global HA setting changes, saved
room plans and cleaning order have been checked with cloud readback. A further
HA check confirmed that suction changes retain two passes and pass changes
retain suction. The original settings were restored and the robot stayed docked.

The experimental branch passed 312 pytest tests and 48 subtests using Home
Assistant 2026.12.3 on Python 3.14, with one existing dependency deprecation
warning. The suite uses synthetic data and mocked cloud requests. The matching
Suction selector, carpet controls and volume slider remain staged for the next
deployment; their presence in this branch does not claim live HA verification.

A physical whole-map Start/resume test through the HA S20 entity is still
pending. S20 live route rendering, room-cleaning starts, carpet editing writes,
custom-plan starts and station commands are not enabled or verified. Schedules
are deferred. Language selection is still being investigated and is not exposed.

## Next map feature

The goal for both the K10+ Pro Combo and S20 is to click or tap a room on the
map and send that vacuum to clean the selected room. The carpet editor is a
separate existing feature. Reuse a shared map UI and coordinate transform,
with model-specific command handling. Keep selected-room feedback visible,
verify current map and room identity before dispatch, and preserve applicable
cleaning settings. Reject stale or unknown rooms without a whole-map fallback.
Room starts and failure cases need controlled model-specific tests before
this UI can be described as working on both models.

Do not commit household maps, identifiers, captures, credentials or certificates.
