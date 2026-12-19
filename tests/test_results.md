# RailOps Server Test Results

Server: server.py (TCP, port 5053, pipe-separated messages)
Test client: test_client.py
All four tests below were run on one laptop (127.0.0.1) with several client windows.

## Summary

| # | Test | What I did | Expected | Actual | Result | Screenshot |
|---|------|------------|----------|--------|--------|------------|
| 1 | Three clients at the same time | Logged in clients a, b and c, then a sent STATUS\|T103\|delayed | a gets OK, b and c both get a NOTIFY | a got OK\|T103 is now delayed, b and c each got NOTIFY\|T103 is now delayed | Pass | test1_three_clients.png |
| 2 | Client disconnects suddenly | Stopped client b with Ctrl+C without logging out, then a sent PLATFORM\|T103\|5 | Server logs the disconnect and keeps running, a gets OK, c gets a NOTIFY | Server printed Connection lost and Disconnected for b, a got OK\|T103 is now on platform 5, c got the NOTIFY | Pass | test2_disconnect_server.png, test2_disconnect_clients.png |
| 3 | Wrong or malformed input | Sent 8 bad commands, an empty line, and VIEW_TRAINS before logging in | An ERROR reply each time, no crash | Every bad input got the expected ERROR reply and the server kept running | Pass | test3_badinput.png |
| 4 | Notification on another client | bob sent REPORT\|T101\|delay\|Signal Failure while alice and other clients were logged in | bob gets OK, the other clients get a NOTIFY | bob got OK\|incident 3 created, the other clients got NOTIFY\|new incident 3 on T101: delay - Signal Failure (reported by bob) | Pass | test4_notification.png |

## Test 3 details

| Input | Reply received |
|-------|----------------|
| HELLO | ERROR\|unknown command |
| STATUS\|T101 | ERROR\|usage STATUS\|train\|status |
| STATUS\|T101\|broken | ERROR\|status must be on time, delayed or cancelled |
| PLATFORM\|T101\|abc | ERROR\|platform must be a number |
| REPORT\|T999\|delay\|test | ERROR\|unknown train |
| REPORT\|T101\|delay\| | ERROR\|type and description cannot be empty |
| ACK\|abc | ERROR\|usage ACK\|incident_id |
| PROGRESS\|99\|resolved | ERROR\|unknown incident |
| (empty line) | No reply, server unaffected |
| VIEW_TRAINS before login | ERROR\|please LOGIN first |

## Notes

- The red Traceback and KeyboardInterrupt text in the Test 2 and Test 4 screenshots comes from the test client being stopped with Ctrl+C. It is not a server error.
- The incident number is 3 in Test 4 because two incidents were created in earlier tests.
- The doubled prompts (> >) are only a display quirk of the simple test client.