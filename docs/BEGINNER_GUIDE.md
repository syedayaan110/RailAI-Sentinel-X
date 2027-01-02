# Getting started with RailAI Sentinel X

[Open RailAI](https://railai-sentinel-x.vercel.app/) · [Track your train](#track-your-train) · [Explore past journeys](#explore-past-journeys) · [How it works](#how-it-works) · [Run it on your computer](#run-it-on-your-computer)

RailAI helps you follow an Indian train, check when it may reach the next station and see how often it ran late on previous journeys. You can try it in your browser without installing anything, signing in or sharing your location.

## Ask about a train

1. [Open Ask RailAI](https://railai-sentinel-x.vercel.app/#ask). For a free practice run, keep the sample and type **When will it reach Lalitpur?**. The answer shows the planned arrival at 11:21 and the sample estimate at 11:30 IST.
2. For a real trip, type **Kerala Express** or **12004**. Choose the right train number and direction when prompted. For an overnight service, select the date it left its first station in the tracker above.
3. Tap **Listen** to hear the answer. To speak, tap the microphone and say each digit separately. Switch to **हिन्दी** before saying **ट्रेन कहाँ है?** If voice input is unavailable, use the keyboard.
4. Try **Which platform?**, **Running days**, **How late is it?** or **Show the route**. Use a station name or code to ask about a particular arrival. **Explain trip** returns to the summary for the displayed train.

![Sample response about Lalitpur](../assets/ask-railai.jpg)

Check the source label. If a lookup fails, the previous trip stays on the tracker. Confirm platforms and coach positions at the station. Never enter a PNR, contact details or payment information.

## Compare two stations

Open [Journey details](https://railai-sentinel-x.vercel.app/#journeyFacts) on the sample. Leave **From** at New Delhi and change **To** to Lalitpur. The train is scheduled to leave at **06:00 IST** and arrive at **11:21 IST**. The sample estimate of **11:30 IST** is nine minutes later.

Press **Play demo** and pause at Lalitpur. The highest recorded delay was 12 minutes and the latest delay is nine minutes. **Time recovered** therefore reads three minutes. You can ask “How much time has it recovered?” to hear the same comparison.

For previous journeys, ask “Average delay at Lalitpur over the last 7 days”. Check the date and report count in the answer. The archive window ends on the last recorded journey.

## Read your first train report

Imagine you're meeting someone at **Gwalior Junction**. When should you expect their train?

1. [Open the tracker](https://railai-sentinel-x.vercel.app/) and scroll past the search box. Look for **12002 Bhopal Shatabdi Express** and the **Sample data** label. Leave the search box empty for this example.
2. Find **Next halt** and **Expected arrival**. The train has passed Morena and is expected at Gwalior Jn at **09:20**.
3. In **Stations**, find **Gwalior Jn**. The scheduled time is **09:08**. The difference is **12 minutes**, which explains the delay shown above the timeline.
4. Tap the station to find it on the map. On a phone, use **Journey** and **Route map** to switch views.

![Sample report for train 12002 showing the train past Morena, 12 minutes late and expected at Gwalior Jn at 09:20 IST](../assets/guide-sample.jpg?v=4)

For a real pickup, look up the journey and check the report time first. All times use Indian Standard Time (IST).

## Follow your own stop

1. Select **My stop** → **Lalitpur Jn**. Look for the amber diamond and the expected arrival at **11:30 IST**. Two stops come first, Gwalior and Jhansi.
2. Press **Play demo** to see the remaining stops change. Use the arrows to go back or forward one station. After the final arrival, **Replay** starts at New Delhi.
3. Pick **Stop history** to see earlier arrivals when the station has archived reports. **Find a stop** is a separate control for checking other stations.
4. Clear your selection with **×**. Your choice only lasts for this train and departure date on the open page. The copy button excludes your choice.

The sample runs locally. Playing it uses no live tracking quota. Live trains advance when a new report arrives. **My stop** provides an on-screen update, so keep checking the report and station announcements.

[See the mobile night view](../assets/phone.jpg?v=4)

## Track your train

1. Enter the train number from your ticket in **Number, name or station**. Keep any leading zeros. Alternatively, type **NDLS to BPL** or **New Delhi → Bhopal**. Select an archive match by tapping it or using the arrow keys and Enter. A missing match may mean the archive has incomplete coverage.
2. Leave **Start date (IST)** blank for the current run, or choose the day the train left its **first station**. If it left Delhi on Friday and you board on Saturday, choose Friday.
3. Tap **Track train**. Check the train name, route, journey date and report time before reading the arrival estimate.

| What you see | What it means |
| --- | --- |
| **Live report** | RailRadar recently reported the train's position. The train may have moved since the time shown. |
| **Last report** or **Saved trip** | You're looking at an earlier observation. Refresh when you have a connection. |
| **Schedule only** | The timetable is available. The actual position is unknown. |
| **Sample data** or **Simulated** | The journey is an example. Use a fresh report for travel. |
| **PF** | Platform number. Confirm it on station displays or through announcements. |

**If a search fails**, the previous train can stay on screen. Check the number above the timeline before using the result. The live service has a shared request limit. You can still explore the archive below. For important updates, check [Indian Railways' enquiry service](https://enquiry.indianrail.gov.in/mntes/).

### Use RailAI on board

- **Check your speed.** Tap **Start ride**, allow location and keep the page visible. The dial measures your phone's movement. A dash means the phone lacks a reliable reading. Tap **Stop** to clear the ride.
- **Prepare for a weak connection.** While online, open the trip and choose **Save trip offline**. Later, use **View saved trip**. The saved report keeps its original timestamp. The bookmark icon saves the train number for another search.
- **Install on your phone.** Choose **Install web app** or use your browser menu. On iPhone, open Safari and choose **Share → Add to Home Screen**. The separate [Android 11+ preview](../mobile/android/README.md) includes a native ride tracker. Physical-device testing is still pending.

[Location and speed details](GPS_TRACKING.md) · [Privacy controls](PRIVACY.md) · [Fix common problems](TROUBLESHOOTING.md)

## Explore past journeys

**How late was train 12002 at Lalitpur?** You can answer this even when live tracking is unavailable.

1. Tap **History**. In **Journey history**, enter **12002** in the **Train** field and tap **Load history**.
2. Under **Station**, choose **LAR · Lalitpur**. LAR is the station code.
3. Set **Window** to **30 days**. Check the date range at the top. The window ends on the train's last archived journey.

![Lalitpur history for train 12002 with 29 reports, an average delay of 18.21 minutes, a median of 17 minutes and six recent visits](../assets/guide-lalitpur.jpg)

In the archive ending **1 September 2026**, there were **29 reports** in that window. The **average** was 18.21 minutes late. The **median** was 17 minutes late, the middle value after sorting all 29 delays.

To check the example yourself, open the [archived reports](https://railai-sentinel-x.vercel.app/api/v7/history?train=12002&station=LAR) and look for `"30":[29,18.21,17.0`. The [field guide](API_REFERENCE.md#read-a-station-history) explains these numbers and the last recorded visit.

Now read the row for **31 August**. The train was due at 11:42, arrived at 11:48 and left at 11:52. It arrived **6 minutes late** and **stopped for 4 minutes**. Those numbers answer different questions.

Try **7 days** to see how the summary changes, or choose **Compare other services at LAR** to explore the station. The recent visits and historical platform counts below the summary cover their own sets of records. [More about the archive](HISTORICAL_ANALYSIS.md)

## How it works

Our team started RailAI during the internal round of Smart India Hackathon 2026. The first prototype used simulated journeys. Today you can check a real train report, look at past stops and compare a forecast with the current delay. [Project credits](../README.md#attribution-and-limitations) · [Release notes](../CHANGELOG.md)

### Where the information comes from

| Passenger question | How RailAI answers it | Explore the work |
| --- | --- | --- |
| Where was the train last seen? | The server asks RailRadar for a report. The website places reported coordinates on a map and lists the stops. | [Live data](../src/sentinelx/live.py) · [Map and timeline](../public/tracker/tracker.js) |
| When might it reach the next stop? | After a confirmed departure, a model estimates how much delay the train may gain or recover. Look for the separate estimate under **RailAI arrival forecast**. | [Prediction code](../src/sentinelx/passenger.py) · [Model guide](MODEL_CARD.md) |
| How often was it late here? | The project groups dated arrival records by train and station. The archive covers 92 selected services. | [Data sources and cleaning](DATASETS.md) · [History calculations](../training/history.py) |
| How fast am I moving? | The phone supplies speed or successive positions. SHIELD checks for sustained stops and can compare them with past station waits. | [Browser tracking](../public/tracker/onboard.js) · [Android source](../mobile/android/src/) |

A report can show **where** a delay first appeared. Stop times alone cannot prove **why** it happened. RailAI leaves the cause unknown when it lacks verified evidence.

### How well did the predictions work?

The project tested the next-stop model on **185,240 trips from one stop to the next** from 2026. The model learned from earlier records. The test compared each estimate with the actual arrival, counting early and late mistakes equally.

| Method | Average size of the error |
| --- | ---: |
| Assume the train stays just as late as when it left the previous station | 9.32 minutes |
| Use RailAI's trained model, LightGBM | 6.68 minutes |

This measure is called **mean absolute error (MAE)**. Individual predictions can miss by more. These figures describe the historical test on selected services. [See the full comparison](BENCHMARKS.md) or [follow the training steps](DATASETS.md#rebuild-on-linux-with-python-312).

The [Research Lab](https://railai-sentinel-x.vercel.app/lab) is a separate place to experiment with simulated journeys, sensors and scheduling. Its example results use different data. [Explore the lab features](FEATURES.md)

## Try a prediction without coding

An **API** lets the website ask the server for information. You can try one request directly without a live train lookup.

1. Open the [interactive API page](https://railai-sentinel-x.vercel.app/docs). Expand **POST /api/v7/arrival** and choose **Try it out**.
2. Replace the example in the request box with the following fictional trip segment. The train left 12 minutes late and is scheduled to travel 40 km in 35 minutes.

```json
{
  "departure_delay": 12,
  "scheduled_minutes": 35,
  "distance_km": 40,
  "departure_hour_ist": 8,
  "origin_date": "2026-03-05"
}
```

3. Choose **Execute**. Look under **Server response** for code **200** and the **Response body**. In version 7.0.0, `delay_min` is **10.8**. The model expects the train to recover about **1.2 minutes** before the next stop.
4. Change only `departure_delay` and choose **Execute** again. Compare the two estimates. If you see **422**, check the field names, numbers and date format against the example.

[API reference](API_REFERENCE.md) · [How the website and server connect](ARCHITECTURE.md)

## Run it on your computer

This part is optional. Install [Python 3.12](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads), then open a terminal. Choose the instructions for your system. The commands download the project, install its tools in a separate folder and start a local copy.

<details>
<summary><strong>Windows PowerShell</strong></summary>

```powershell
git clone https://github.com/syedayaan110/RailAI-Sentinel-X.git
Set-Location RailAI-Sentinel-X
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn app:app --port 8000
```

</details>

<details>
<summary><strong>macOS or Linux</strong></summary>

```bash
git clone https://github.com/syedayaan110/RailAI-Sentinel-X.git
cd RailAI-Sentinel-X
python3.12 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m uvicorn app:app --port 8000
```

</details>

Already downloaded the project? Open the folder containing `app.py` and skip the first two commands.

Keep the terminal open and visit [your local tracker](http://127.0.0.1:8000/). Look for the same **12002** sample, then try the history steps above. Press **Ctrl+C** in the terminal to stop the server.

The sample, history summaries and prediction example work without a key. For live train searches on your own computer, follow the [RailRadar setup guide](TRACKER.md). Keep your key private.

[Run the tests](QUICKSTART.md#4-run-checks) · [See what's planned](ROADMAP.md) · [Browse all documentation](INDEX.md) · [Project home](../README.md)
