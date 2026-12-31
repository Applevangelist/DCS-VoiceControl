# What the bot understands

[Deutsch](COMMANDS.md) | English

You may say your callsign and the name of the station first, but you do not have to: the frequency decides who is called.
Example: "Batumi Tower, Enfield one one, request taxi". Only one command per call.

## AWACS / GCI

| You say | What happens |
|---|---|
| "check in", "checking in" | Check in |
| "check out", "checking out" | Check out |
| "picture", "request picture" | Picture |
| "bogey dope" | Nearest enemy |
| "declare" | Ask if the aircraft near you is friend or foe |
| "show task", "say task", "request tasking" | Show your task |
| "awacs info", "say info" | Information about the AWACS |
| "commit", "committing" | Accept the task ¹ |
| "unable" | Refuse the task ¹ |
| "abort", "aborting" | Abort the task ¹ |
| "hostile", "identified hostile" | Report the target as hostile ² |
| "neutral", "identified neutral" | Report the target as neutral ² |
| "friendly", "identified friendly" | Report the target as friendly ² |

¹ only with `PlayerCapAssignment`, ² only with ROE POLICE or VID

## Tower, ground, approach, departure

| You say | What happens |
|---|---|
| "radio check" | Radio check |
| "airbase info", "airfield information" | Information about the airbase |
| "atis", "request atis", "request weather" | ATIS |
| "request traffic", "traffic information" | Traffic at the airbase |
| "request startup", "request engine start" | Engine start |
| "request taxi", "ready to taxi" | Taxi |
| "abort taxi", "cancel taxi" | Abort taxi |
| "request takeoff", "ready for takeoff", "ready for departure" | Takeoff |
| "abort takeoff", "cancel takeoff" | Abort takeoff |
| "inbound", "inbound for landing" | Approach via the holding |
| "inbound visual", "visual approach", "inbound for visual approach" | Visual approach |
| "abort inbound", "cancel inbound" | Abort the approach |
| "request vector", "vector to holding" | Heading to the holding or the airbase |
| "holding", "established holding" | Arrived at the holding |
| "abort holding", "leaving holding" | Leave the holding |
| "direct approach", "straight in approach", "request landing", "airfield in sight" | Land directly |
| "confirm landing", "confirm approach", "confirming approach", "on final" | Confirm the landing |
| "abort landing", "going around" | Go around |
| "request parking", "reserve parking" | Reserve a parking spot |
| "cancel parking" | Cancel the reservation |
| "arrived at parking", "on the blocks" | Arrived at the parking spot |

## Carrier: marshal

| You say | What happens |
|---|---|
| "request marshal", "marking moms", "marshal inbound" | Check in with marshal |
| "commencing", "request commence" | Start the approach |
| "request refueling", "request tanker" | Refueling |
| "spinning", "request spin" | Spin in the pattern |
| "emergency landing", "declaring emergency" | Emergency landing |
| "carrier info", "say brc" | Information about the carrier |
| "weather report", "say weather" | Weather at the carrier |
| "my status", "say status" | Your status |
| "my grades", "say grades" | Your landing grades |
| "radio check", "marshal radio check" | Radio check |

## Carrier: LSO

| You say | What happens |
|---|---|
| "radio check", "paddles radio check", "lso radio check" | Radio check |
| "my status", "say status" | Your status |
| "my grades", "say grades" | Your landing grades |

## Intercom: CTLD and CSAR

Use the key for "Intercom PTT" in SRS. Say "crew" or "chief" before every command.

| You say | What happens |
|---|---|
| "chief, load crates", "chief, load all" | Load all crates nearby |
| "chief, drop crates", "chief, unload crates" | Drop all crates |
| "chief, drop troops", "chief, ropes ropes ropes", "chief, unload troops" | Drop all troops, on the ground or in a hover |
| "chief, extract troops" | Pick up dropped troops nearby |
| "chief, build crates" | Build the crates |
| "chief, repair crates", "chief, start repair" | Repair |
| "chief, say cargo", "chief, cargo status" | Show your cargo |
| "chief, drop smoke", "chief, pop smoke" | Smoke at your position |
| "chief, drop beacon" | Drop a radio beacon |
| "chief, list survivors", "chief, active rescues" | CSAR: list the survivors |
| "chief, who is on board", "chief, passenger status" | CSAR: who is on board |
| "chief, request flare", "chief, request signal flare" | CSAR: the pilot on the ground fires a flare |
| "chief, request smoke", "chief, request signal smoke" | CSAR: the pilot on the ground pops smoke |
| "chief, request strobe", "chief, request infrared strobe" | CSAR: the pilot on the ground switches on an IR strobe ³ |

³ only with `AllowIRStrobe`

## Good to know

- Small deviations are fine. If the bot is not sure, you get "Say again?" (not from the LSO or on the intercom).
- Aborts, "check out" and the emergency landing must be spoken more precisely than the rest.
- Readbacks such as "cleared for takeoff" or "holding short runway one three" do nothing.
