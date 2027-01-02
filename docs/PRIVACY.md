# Privacy and retention

RailAI is an independent passenger pilot. Tracking a train and measuring a device are separate choices. The website needs no account.

| Action | What leaves the device | Storage and controls |
| --- | --- | --- |
| Find a train | Text queries go to the app, and number and optional origin day can go to RailRadar via the server | Five-minute server snapshots, ten-day inactive run learning expiry and aggregate error statistics. Browser bookmarks and recent searches can be cleared. |
| Ask RailAI | The browser classifies typed questions locally. Words interpreted as a train name can go to RailRadar through the app. Numbers and optional dates use the same tracker as above. History reads the archive. | The directory caches filtered matches under a hash of the normalized name for up to an hour. The open tab can reuse up to eight name searches for five minutes. Clear offline data or close the tab to remove this in-memory list. RailAI keeps no chat log. Avoid including personal details. |
| Speak or listen | Voice input starts when you press the microphone. The browser or operating system may process voice and read-aloud text through a remote speech service. | RailAI receives no audio recording. Tap the microphone again to cancel or use the keyboard. You can revoke microphone access in browser settings. |
| Play demo or choose My stop | Playback and the destination selection run in the page. Map requests can indicate the area viewed. | The destination selection clears on reload or when switching runs. Copying a summary excludes this selection. |
| Explore history | Train and station selections, dates and route filters go to the app. The server can request a public train file from Hugging Face. | Saved offline trip and summary are local until cleared. Saved results age and must be rechecked. |
| Start ride | No GPS stream is sent to RailAI. The operating system may use external positioning services. Map tiles requested from OpenStreetMap can indicate the area viewed. | Web session state clears on Stop. Optional matched stops stay locally for up to seven days and can be deleted in the ride panel. Native ride state is in memory. |
| Start journal | Local entries stay in the browser unless sharing is offered and separately chosen. | Seven-day expiry with cleanup on access. See [export, withdrawal and retry](CONTRIBUTIONS.md). |
| Load app | Vercel, unpkg, map servers and other resources used by the optional lab can see normal request information such as IP address. | Provider policies apply. The service worker caches app files and Leaflet. It does not automatically store live API responses or map tiles. |

Do not include personal identifiers or tickets. Device storage is unencrypted and anyone who can use your browser may be able to see it. On a shared device, withdraw any shared journal while online, remove downloads and clear site storage. Revoke location access through system or browser settings. Use the repository's issues for general feedback without posting trip details, tokens or credentials.

Server operators must review provider terms, set access and quota controls, restrict database access, define retention for backups and review legal requirements before enabling shared intake. The admin dashboard requires a separate bearer secret and returns aggregate metrics. No analytics SDK or background passenger tracking is required.
