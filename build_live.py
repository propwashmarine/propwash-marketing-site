from pathlib import Path
from html import escape
import hashlib
import json
import re
import shutil
import subprocess


ROOT = Path(__file__).parent
TEMPLATE = ROOT / "src" / "v4-template.html"
CITY_TEMPLATE = ROOT / "src" / "city-template.html"
MEMBERSHIP_TEMPLATE = ROOT / "src" / "membership-template.html"
LEGAL_CONTENT = ROOT / "src" / "legal"
MEDIA = Path("/Volumes/Jack's Hard Drive/Propwash/Website Media")
# When the source media drive isn't mounted (any machine but Jack's), the build
# reuses the already-optimized assets committed under assets/v4 instead of
# re-deriving them. Behavior is identical when the drive IS present.
MEDIA_AVAILABLE = MEDIA.exists()
DERIVED = ROOT / "src" / "media-derived"
OUT = ROOT / "assets" / "v4"
DIST = ROOT / "dist"
PORTAL_DEMO_PARTIAL = ROOT / "src" / "components" / "portal-demo.html"
PORTAL_DEMO_ASSETS = ROOT / "assets" / "portal-demo"
PORTAL_IMAGES = ROOT / "assets" / "portal"
BASE_URL = "https://propwashmarine.com"

# --- Google Analytics (GA4) — injected into every built page ---
GA_MEASUREMENT_ID = "G-FVLD2T92XC"
GA_TAG = f"""<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>
<script>
window.dataLayer = window.dataLayer || [];
function gtag(){{dataLayer.push(arguments);}}
gtag('js', new Date());
gtag('config', '{GA_MEASUREMENT_ID}');
// Lead tracking: phone taps + form submits (thank-you page) as GA4 events
document.addEventListener('click',function(e){{var a=e.target.closest&&e.target.closest('a[href^="tel:"]');if(a)gtag('event','phone_call_click');}});if(location.pathname.indexOf('/thank-you')===0)gtag('event','generate_lead');
</script>
<script src="/lead-source.js" defer></script>"""

def inject_ga(path):
    if not path.exists():
        return
    text = path.read_text()
    if GA_MEASUREMENT_ID in text:
        return
    path.write_text(text.replace("<head>", "<head>\n" + GA_TAG, 1))

LEGAL_PAGES = {
    "privacy": {
        "title": "Privacy Policy — Propwash Marine Detailing",
        "description": "Privacy Policy for Propwash Marine Detailing LLC.",
    },
    "terms": {
        "title": "Terms of Service — Propwash Marine Detailing",
        "description": "Terms of Service for Propwash Marine Detailing LLC.",
    },
    "refund": {
        "title": "Refund & Cancellation Policy — Propwash Marine Detailing",
        "description": "Refund and Cancellation Policy for Propwash Marine Detailing LLC.",
    },
}

CITY_ORDER = [
    ("stuart", "Stuart"),
    ("jupiter", "Jupiter"),
    ("palm-beach", "Palm Beach"),
    ("delray-beach", "Delray Beach"),
    ("boca-raton", "Boca Raton"),
    ("deerfield-beach", "Deerfield Beach"),
    ("lighthouse-point", "Lighthouse Point"),
    ("pompano-beach", "Pompano Beach"),
    ("fort-lauderdale", "Fort Lauderdale"),
]

# Page-specific city copy. Check every local fact against a source before adding it
# (rules: propwash-wake/website/WRITING.md).
CITY_DATA = {
    "boca-raton": {
        "city": "Boca Raton",
        "county": "Palm Beach County",
        "hero_image": "assets/v4/hero-poster.webp",
        "neighbors": ["delray-beach", "deerfield-beach"],
        "title": "Mobile Boat Detailing in Boca Raton, FL | Propwash Marine",
        "meta_description": "We're based in Boca Raton and detail boats at your dock, lift, Slip or driveway. Washes, Full Details, compounding, wax and ceramic. Free quotes.",
        "intro": [
            "We're based in Boca Raton, and we come to your boat. We work at private docks, marina Slips, on lifts and in driveways, on anything from one wash to compounding and ceramic coating.",
            "Tell us what you run and where it sits. We'll send you a price in writing, and you don't need to be there for the work.",
        ],
        "local_heading": "After a Saturday on Lake Boca.",
        "local_body": [
            "A day anchored on Lake Boca leaves sunscreen on the seats, spilled drinks in the cup holders and footprints in the non-skid. Run out the inlet and you bring salt home too.",
            "Most of that comes off easily the same week. After a month in the sun, the spills have set into stains and the salt has started rust spots around the screws and hinges. Regular washes get to it before then.",
        ],
        "local_notes": [
            ("Behind a guard gate", "If you live in Royal Palm Yacht & Country Club or another gated community, add us to the guest list for the day. Give us any codes ahead of time and we'll take it from there."),
            ("On a lift", "A lift keeps the hull out of the water. It doesn't keep off the sun or the salt air, so the deck, glass and rails still need regular washing."),
            ("On a trailer", "If you launch at Silver Palm Park and keep the boat at home, we can work in the driveway. We need room to walk around it and a hose connection."),
        ],
        "faqs": [
            ("How often should I have my boat washed in Boca?", "Every week or two if it sits outside and you use it most weekends. Once a month can be enough for a covered boat that you rinse after every trip. Tell us how you use it and we'll suggest a schedule."),
            ("Can you get mildew off the seats?", "Usually, yes. Cleaning mold and mildew off the seats is part of a Full Detail. If it has stained the vinyl itself, it may lighten and not come out completely. We'll tell you that before we start."),
            ("Should I get wax or ceramic coating?", "Wax makes sense if the gelcoat is in good shape and you're happy to redo it. Ceramic costs more and lasts longer, but any oxidation has to be compounded off first. Send us photos and we'll tell you which one we'd do."),
            ("Do you also go to Delray Beach, Highland Beach and Deerfield Beach?", "Yes, all three. They're the next towns up and down the coast from us."),
        ],
        "cta_title": "Tell us about your boat.",
        "cta_body": "Send the length, the make and where you keep it in Boca. Add a photo of anything that bothers you. The quote is free.",
    },
    "delray-beach": {
        "city": "Delray Beach",
        "county": "Palm Beach County",
        "hero_image": "assets/v4/gallery1.webp",
        "neighbors": ["boca-raton", "deerfield-beach"],
        "title": "Mobile Boat Detailing in Delray Beach, FL | Propwash Marine",
        "meta_description": "Boat detailing in Delray Beach at your dock, lift or Slip, including liveaboards at the City Marina. We're based next door in Boca Raton.",
        "intro": [
            "Delray Beach is the next town up from us, so getting to your boat is easy. We'll wash, detail, wax or ceramic coat it wherever it's tied up.",
            "Call or send the boat's details, and we'll write up a price. You can be at work while we do it.",
        ],
        "local_heading": "Living aboard? We'll work around you.",
        "local_body": [
            "The Delray Beach City Marina has a couple dozen Slips, and some of the people in them live on their boats. Detailing a home is different from detailing a boat that's locked up. We need to know which parts you're using, when you want quiet and what should stay where it is.",
            "Tell us that up front and we can do the outside one day and the cabin another.",
        ],
        "local_notes": [
            ("At the City Marina", "Let the marina office know we're coming, and tell us if they have rules about hoses, products or parking."),
            ("Behind your house", "We need a way to the dock and a working spigot. If a gate or alarm is involved, send the code before the day."),
        ],
        "faqs": [
            ("Can you clean the cabin while I'm living in it?", "Yes. Clear off the surfaces you want done and put away valuables. We'll agree on the areas and the hours before we start."),
            ("Do you go to Boynton Beach and Gulf Stream?", "Yes, we cover both."),
            ("Can I book one wash without joining a plan?", "Yes. That's our Captain's Wash. If the boat has rust spots or stains a wash won't fix, we'll tell you a Full Detail makes more sense."),
        ],
        "cta_title": "We're one town over.",
        "cta_body": "Tell us the make, the length and which dock it's on in Delray. The quote is free.",
    },
    "deerfield-beach": {
        "city": "Deerfield Beach",
        "county": "Broward County",
        "hero_image": "assets/v4/gallery3.webp",
        "neighbors": ["boca-raton", "lighthouse-point"],
        "title": "Boat Detailing in Deerfield Beach, FL | Propwash Marine",
        "meta_description": "Boat detailing in Deerfield Beach for boats that fish: blood, bait and salt cleaned off, rust spots treated, gelcoat restored. We come to you.",
        "intro": [
            "If you fish out of Deerfield Beach, we'll clean up after it. We come to your dock, lift, Slip or driveway for anything from one wash to a full compound and polish.",
            "Tell us the boat and how often it goes out. We'll put a price in writing.",
        ],
        "local_heading": "Fish blood doesn't wait.",
        "local_body": [
            "Rinsed off at the dock, blood is a two-minute job. Baked on by the next morning, it stains gelcoat and vinyl and gets into the texture of the non-skid. Bait and scales do the same thing in the fish box, and that's where the smell comes from.",
            "Salt is slower. It sits in the rod holders, the hinges and the tower welds until rust runs down from them. A Full Detail goes after those spots by hand.",
        ],
        "local_notes": [
            ("When you get back in", "Rinse the cockpit first, before the blood dries. Then do the rods, the tower and the outboards. Leave the fish box open so it can dry."),
            ("If you launch at Pioneer Park", "That ramp is on the Hillsboro Canal and it's salt water, so the trailer needs a fresh water rinse as much as the boat does."),
        ],
        "faqs": [
            ("Can you get old blood stains out of non-skid?", "Often. It takes a cleaner and a brush, and a stain that's been there for months may only fade. Send a photo and we'll give you an honest guess."),
            ("Do you clean towers and hardtops?", "Yes. Tell us if the boat has a tower when you ask for a price, because it adds time."),
            ("I fish every weekend. What plan makes sense?", "Weekly or every two weeks. Gold adds a Full Detail every month, which is what keeps rust and stains from piling up on a boat that works that hard."),
        ],
        "cta_title": "What are you fishing on?",
        "cta_body": "Tell us the make, the length and if it has a tower. The quote is free.",
    },
    "pompano-beach": {
        "city": "Pompano Beach",
        "county": "Broward County",
        "hero_image": "assets/v4/compound.webp",
        "neighbors": ["lighthouse-point", "fort-lauderdale"],
        "title": "Boat Detailing in Pompano Beach, FL | Propwash Marine",
        "meta_description": "Boat detailing in Pompano Beach in your driveway, on your lift or at your dock. Trailer boats, center consoles and yachts. Free quotes.",
        "intro": [
            "Got a boat on a trailer in Pompano Beach? We'll detail it in your driveway. Boats on a lift or in a Slip are fine too.",
            "Tell us what it is and what shape it's in, and we'll send a price in writing.",
        ],
        "local_heading": "A driveway is a good place to fix gelcoat.",
        "local_body": [
            "A trailer boat gets the same sun as one at a dock, and more of the hull is out in it. That's why the side facing south is often the chalky one. The good news is that on a trailer we can walk right up to nearly all of it, which makes compounding and polishing much easier than leaning off a dock.",
            "If you launch at Alsdorf Park, the ramp puts you straight into the salt water of the Intracoastal. Rinse the boat and the trailer when you get home, brakes and rollers too.",
        ],
        "local_notes": [
            ("What we need in the driveway", "Room to walk all the way around, a hose, and an outlet if we're running polishers. Shade helps but we can do without it."),
            ("If it's covered", "Pull the cover back now and then. Trapped damp grows mildew on the seats, and it's easier to catch early."),
        ],
        "faqs": [
            ("How do I know if it needs compounding or just wax?", "Rub the hull with a dark cloth. White powder means oxidation, and that has to be compounded off. If the cloth stays clean and the hull still shines, wax is enough."),
            ("Will my HOA let you work in the driveway?", "Check before you book. Some HOAs have rules on hours, water use or outside crews. Tell us what they are and we'll plan around them."),
            ("Do you do small boats?", "Yes. Bay boats, skiffs and center consoles are all welcome. The price goes by length, so a small boat costs less."),
        ],
        "cta_title": "Send us the before picture.",
        "cta_body": "A photo of each side, the length and the make are enough for us to start. The quote is free.",
    },
    "lighthouse-point": {
        "city": "Lighthouse Point",
        "county": "Broward County",
        "hero_image": "assets/v4/detailTower.webp",
        "neighbors": ["deerfield-beach", "pompano-beach"],
        "title": "Boat Detailing in Lighthouse Point, FL | Propwash Marine",
        "meta_description": "Boat detailing in Lighthouse Point at the dock behind your house or your Slip. Regular washes, Full Details, compounding, wax and ceramic.",
        "intro": [
            "Your boat is probably right behind your house, and that's where we'll work on it. We do washes, Full Details, compounding, wax and ceramic coating in Lighthouse Point, on the lift or in the water.",
            "You don't have to wait around for us. Give us a way to the dock, and look at the photos when we're done.",
        ],
        "local_heading": "White spots after you rinse?",
        "local_body": [
            "With 18 miles of waterways in Lighthouse Point, a lot of boats live a few steps from a garden hose. Hosing yours off gets rid of the salt. But if it dries in the sun, the minerals in the hose water stay behind, and those are the white spots you see on dark gelcoat and glass.",
            "The fix is boring: dry the boat. We dry by hand after every wash. If the spots have already baked on, they may need a spot remover or a polish.",
        ],
        "local_notes": [
            ("If you rinse it yourself", "Do it in the shade or late in the day, and dry the glass and any dark gelcoat before the sun does."),
            ("At the Yacht Club", "If you keep the boat at Lighthouse Point Yacht Club, ask the dock office how they want outside crews to check in, and pass it on to us."),
        ],
        "faqs": [
            ("Can you get white water spots off the hull?", "Usually. Fresh ones come off with a spot remover. Older ones can etch into the surface and need polishing."),
            ("Can you come on a set schedule?", "Yes. That's what a membership is: every week, every two weeks or every month, with photos after each visit."),
            ("Do you need me home to let you in?", "No. A side gate and a hose we can use are enough. Send any codes ahead of time."),
        ],
        "cta_title": "Tell us what's on the dock.",
        "cta_body": "Send the length, the make and how you get to the water from the street. The quote is free.",
    },
    "fort-lauderdale": {
        "city": "Fort Lauderdale",
        "county": "Broward County",
        "hero_image": "assets/v4/detailMain.webp",
        "neighbors": ["pompano-beach", "lighthouse-point"],
        "title": "Boat Detailing in Fort Lauderdale, FL | Propwash Marine",
        "meta_description": "Boat detailing in Fort Lauderdale at your dock, lift or marina Slip. Center consoles to yachts: washes, Full Details, compounding and ceramic.",
        "intro": [
            "Keep your boat in Fort Lauderdale? We'll come to it. We wash, detail, compound and ceramic coat boats at home docks, on lifts and in marina Slips, including yachts over 50 feet.",
            "Tell us the boat and where it's tied up. We'll send a price in writing, and we send photos when the work is done.",
        ],
        "local_heading": "First, how do we get to the boat?",
        "local_body": [
            "In Fort Lauderdale that's a real question. Your boat could be behind a house in Las Olas Isles or Rio Vista, on the New River downtown, or at the far end of a marina dock with paid parking. We ask about parking, gates and dock access when we quote, so nobody is calling you from the street on the day.",
            "The next question is size, because surface area is what takes the time. A 28-foot center console and a 60-foot yacht both need the salt off. The yacht also has more decks, more glass and a lot more stainless, so we quote boats over 50 feet one at a time.",
        ],
        "local_notes": [
            ("Behind the house", "We work from your dock or with the boat up on the lift. We need a way through to the back yard and a hose connection near the boat."),
            ("At a marina", "Ask the dockmaster what they need from outside crews before we come. Some want us to check in or be on a list. Tell us the rules and we'll follow them."),
            ("With a captain or manager", "If someone else looks after the boat, give us their number. We can set up access and timing with them directly."),
        ],
        "faqs": [
            ("Do you detail yachts over 50 feet?", "Yes. We quote each one on its own, and the same goes for any boat with a tower or more than one deck. Send the length, the layout and a few photos so we can work out how long it will take."),
            ("Can you detail my boat while it's in the water?", "Yes. We can wash and detail it right in the Slip, from the waterline up. If compounding or coating would go better with the boat on a lift or trailer, we'll say so in the quote."),
            ("Do you clean the cabin too?", "Yes. A Full Detail includes the interior. If the cabin needs more than that, such as shampooed upholstery, the headliner, the galley or the head, we quote an interior deep cleaning."),
            ("Which parts of Fort Lauderdale do you cover?", "All of it, including Las Olas Isles, Rio Vista, Coral Ridge, Harbor Beach and the New River. Fort Lauderdale is the south end of our area. If you're farther south, call and ask."),
        ],
        "cta_title": "Tell us where it's tied up.",
        "cta_body": "Send the length, the make and the dock or marina, plus anything we should know about parking or access. The quote is free.",
    },
    "palm-beach": {
        "city": "Palm Beach",
        "county": "Palm Beach County",
        "hero_image": "assets/v4/memberPlatinum.webp",
        "neighbors": ["jupiter", "delray-beach"],
        "title": "Mobile Boat Detailing in Palm Beach, FL | Propwash Marine",
        "meta_description": "Boat detailing in Palm Beach at your dock, lift or Slip. Washes, Full Details, wax and ceramic coating, with photos sent to you after every visit.",
        "intro": [
            "We wash, detail, wax and ceramic coat boats in Palm Beach, right where you keep them. That can be the dock behind your house, a lift, or a Slip on the Lake Worth Lagoon.",
            "You don't have to be in town. Give us access and we'll send you photos when the boat is done.",
        ],
        "local_heading": "The boat ages while you're away.",
        "local_body": [
            "A boat docked on the Lake Worth Lagoon sits in salt water and full sun even when nobody uses it. Salt dries on the rails and glass. Rust spots start around the screws and hinges. Leave it long enough and the gelcoat turns dull and chalky. That's oxidation, and removing it takes a compound and polish.",
            "If you're only in Palm Beach for part of the year, plan for the months you're gone. Regular washes keep the salt from building up, and you can look through the photos from every visit wherever you are.",
        ],
        "local_notes": [
            ("At your house", "Tell us about the gate, the alarm, the dog and the best way to walk to the dock. We keep those notes with your boat so you only explain it once."),
            ("At the marina", "If you're at the Town of Palm Beach Marina or another one nearby, ask the dock office what it needs from outside crews. We'll follow whatever they ask for."),
            ("Before you fly in", "Give us the date you arrive. We'll plan the wash or Full Detail ahead of it, with some room for rain."),
        ],
        "faqs": [
            ("Do I need to be in Palm Beach when you come?", "No. We need permission to be there, a way to reach the boat and fresh water at the dock. You'll get photos when we finish."),
            ("My boat sat all summer. What does it need?", "Probably a Full Detail first. Then rub a clean hand along the hull. If it comes away white, the gelcoat is oxidized. Oxidation removal means a compound and polish, and that has to happen before wax or ceramic. Send us photos and we'll tell you what we see."),
            ("Do you go to West Palm Beach, North Palm Beach and Palm Beach Gardens?", "Yes. We go as far north as Stuart, so all three are on our way. Just tell us where the boat is."),
            ("Do you work on sportfish and larger yachts?", "Yes. Towers, extra decks and anything over 50 feet add a lot of surface to clean, so we price those boats individually. Send the length and a few photos."),
        ],
        "cta_title": "Tell us where you keep it.",
        "cta_body": "Send the length and the make. If you're out of town, a recent photo from whoever checks on the boat is plenty. The quote is free.",
    },
    "jupiter": {
        "city": "Jupiter",
        "county": "Palm Beach County",
        "hero_image": "assets/v4/covers.webp",
        "neighbors": ["palm-beach", "stuart"],
        "title": "Mobile Boat Detailing in Jupiter, FL | Propwash Marine",
        "meta_description": "Boat detailing in Jupiter at your dock, lift, Slip or driveway. We get out the sand, salt and stains, and fix dull gelcoat. Free quotes.",
        "intro": [
            "We'll come to your boat in Jupiter and wash it, detail it, or bring back gelcoat that's gone dull. Dock, lift, Slip or driveway all work.",
            "Send a few photos and tell us where it's kept. You'll get a written price, and photos again when we finish.",
        ],
        "local_heading": "The sandbar comes home with you.",
        "local_body": [
            "After an afternoon at the Jupiter sandbar there's sand in the non-skid, the cup holders and the bottom of every compartment. A quick hose-down pushes a lot of it into corners and drains. In a Full Detail we open the hatches and get it out.",
            "The water changes here too. The Loxahatchee starts fresh, turns brackish, and meets the salt at the Jupiter Inlet. A boat that does all three in one day needs a proper rinse afterward, including the parts you don't see from the dock.",
        ],
        "local_notes": [
            ("Before you leave the sandbar", "Keep a bucket of water by the ladder and have everyone dip their feet. It saves your non-skid and your drains."),
            ("On a trailer", "If you launch at Burt Reynolds Park, we can meet the boat at your house afterward. Leave the hatches and drains where we can get to them."),
        ],
        "faqs": [
            ("Do you clean inside the compartments?", "Yes, as part of a Full Detail. Take out anything you don't want moved or wet, and we'll do the rest."),
            ("Do you go to Tequesta and Juno Beach?", "Yes. Both are between Stuart and Fort Lauderdale, which is the stretch we cover."),
            ("My gelcoat looks dull even after a wash. Why?", "It's probably oxidized. Washing can't fix that, and wax only hides it for a while. It needs a compound and polish, then something on top to protect it."),
        ],
        "cta_title": "Where's the boat in Jupiter?",
        "cta_body": "Send the address or marina, the length and the make. Photos of the deck and the hull side are the most useful. The quote is free.",
    },
    "stuart": {
        "city": "Stuart",
        "county": "Martin County",
        "hero_image": "assets/v4/blog3.webp",
        "neighbors": ["jupiter", "palm-beach"],
        "title": "Mobile Boat Detailing in Stuart, FL | Propwash Marine",
        "meta_description": "Boat detailing in Stuart at your dock, Slip, lift or driveway. We clean off salt, rust spots and brown river stains, and restore chalky gelcoat.",
        "intro": [
            "We detail boats in Stuart at your dock, in your Slip, on the lift or on the trailer, from the downtown riverfront to the Manatee Pocket.",
            "Send us the boat and a photo of what's bothering you. We'll tell you what it needs and put the price in writing. You don't have to be there for the work.",
        ],
        "local_heading": "That brown line on the hull.",
        "local_body": [
            "Fresh water coming down the St. Lucie River is often dark with tannins, the same thing that colors tea. It leaves a brown stain along the waterline, and it shows most on a white hull. Run out the St. Lucie Inlet and you add salt to the rails, glass and tower.",
            "Those are two different jobs. A wash takes care of fresh salt. The brown line needs a stain remover, and we include mild stain removal in a Full Detail. If the gelcoat has gone chalky, it soaks up stains faster, so compounding and wax will help keep the next one from setting in.",
        ],
        "local_notes": [
            ("After a run offshore", "Rinse the boat with fresh water the same day, even if we're coming that week. Start with the rails, hinges and tower, where rust shows up first."),
            ("On a trailer", "If you launch at Sandsprit Park and tow the boat home, we can detail it in your driveway. On the trailer it's easy to reach that stained waterline."),
            ("On a mooring", "If the boat is on a mooring in the Manatee Pocket, plan to bring it to a dock for the day. We need to step aboard and hook up to fresh water."),
        ],
        "faqs": [
            ("Can you get the brown waterline stain off?", "Usually. A Full Detail takes care of a mild one. If it has been there a long time or the gelcoat is chalky, it may need compounding too. A close-up photo tells us a lot."),
            ("Do you really come up to Stuart from Boca Raton?", "Yes. Stuart is the north end of the area we cover. We bring the crew and the products, and all we need from you is access and fresh water."),
            ("Do you go to Port Salerno, Palm City and Jensen Beach?", "Port Salerno, yes. Palm City and Jensen Beach are right at the edge of our area, so call or send the address and we'll give you a straight answer."),
            ("Will wax stop the river stains?", "It won't stop them, but a waxed hull is easier to clean than bare gelcoat because the stain has less to soak into. Ceramic coating lasts longer than wax and helps the same way."),
        ],
        "cta_title": "Send us a photo of the hull.",
        "cta_body": "Add the length, the make and where the boat sits in Stuart. We'll tell you if it needs a wash, a Full Detail or compounding. The quote is free.",
    },
}

# Services and steps are the same in every city, so they are written once here. A city page
# uses them plus the local section and FAQ in its CITY_DATA entry.
CITY_SERVICES = [
    ("Captain's Wash", "One wash, no plan needed. We clean the hull sides, deck, non-skid, glass and rails, rinse off the salt and dry it by hand."),
    ("Full Detail", "The wash, plus everything a wash skips: rust spots, stainless, mild stains, hatch lips, compartments, seats and interior. Start here if the boat has been sitting."),
    ("Wax Protection", "A Full Detail, then wax applied by machine. It's for gelcoat that's in good shape and needs protecting."),
    ("Compound + Polish", "For gelcoat that has gone dull or chalky. We cut the oxidation off by machine, then polish until the shine comes back."),
    ("Ceramic Coating", "Lasts longer than wax and makes the boat easier to wash. We correct the gelcoat first and never coat over oxidation or old wax."),
    ("Membership Plans", "Washes every week, every two weeks or every month, with photos after each visit. Gold adds a Full Detail every month."),
]
CITY_STEPS = [
    ("Tell us about the boat.", "Length, make and where it sits. Photos of the worst spots help."),
    ("Get a price in writing.", "We quote what the boat needs. If a wash is enough, we'll tell you."),
    ("We come to it.", "Give us a way to reach the boat and a fresh water hookup. If the weather is bad, we move the visit."),
    ("See the photos.", "We send them when we're done, so you can check the work from anywhere."),
]
CITY_SHARED_FAQS = [
    ("How much does it cost?", "It depends on the length, the shape the boat is in and the work it needs. A 30-foot boat that gets washed every week is a much smaller job than one that has gone chalky. Tell us about yours and we'll send a price in writing. Quotes are free."),
]


def require_replace(text: str, old: str, new: str) -> str:
    if old not in text:
        raise RuntimeError(f"Expected source fragment was not found: {old[:120]}")
    return text.replace(old, new)



# The Owner Portal demo is one shared component: markup in src/components/portal-demo.html,
# styles and behavior in assets/portal-demo/. Any page can drop it in with these two helpers.
# /assets/* is cached as immutable, so every URL carries a hash of the component and its screens.
def portal_demo_version() -> str:
    digest = hashlib.sha1()
    for path in sorted([*PORTAL_DEMO_ASSETS.glob("demo.*"), *PORTAL_IMAGES.glob("portal-*.webp")]):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


def portal_demo_head(preload_first_screen: bool = False) -> str:
    version = portal_demo_version()
    tags = [f'<link rel="stylesheet" href="/assets/portal-demo/demo.css?v={version}">']
    if preload_first_screen:
        tags.append(f'<link rel="preload" as="image" href="/assets/portal/portal-my-slip.webp?v={version}">')
    tags.append(f'<script src="/assets/portal-demo/demo.js?v={version}" defer></script>')
    return "\n".join(tags)


def portal_demo_markup() -> str:
    return PORTAL_DEMO_PARTIAL.read_text().strip()

def save_image(source: Path, destination: Path, longest_side: int = 2000, quality: int = 84) -> None:
    subprocess.run(
        ["sips", "-Z", str(longest_side), "-s", "format", "jpeg", "-s", "formatOptions", str(quality), str(source), "--out", str(destination)],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def render_tokens(template: str, values: dict[str, str]) -> str:
    rendered = template
    for name, value in values.items():
        rendered = rendered.replace("{{" + name + "}}", value)
    unresolved = sorted(set(re.findall(r"{{([A-Z_]+)}}", rendered)))
    if unresolved:
        raise RuntimeError(f"Unresolved city-template tokens: {', '.join(unresolved)}")
    return rendered


def render_city_page(slug: str, data: dict, shared_styles: str) -> str:
    city = data["city"]
    canonical_url = f"{BASE_URL}/boat-detailing-{slug}/"
    intro_html = "".join(f"<p>{escape(sentence)}</p>" for sentence in data["intro"] if sentence)

    def service_name(name: str) -> str:
        href = "/membership/" if name == "Membership Plans" else "/services/"
        return f'<a href="{href}">{escape(name)}</a>'

    services_html = "".join(
        f'<article class="pw-cityservice"><span>{number:02d}</span><h3>{service_name(name)}</h3><p>{escape(description)}</p></article>'
        for number, (name, description) in enumerate(CITY_SERVICES, 1)
    )
    steps_html = "".join(
        f'<article class="pw-citystep"><span>{number:02d}</span><h3>{escape(name)}</h3><p>{escape(description)}</p></article>'
        for number, (name, description) in enumerate(CITY_STEPS, 1)
    )
    if len(data["neighbors"]) != 2:
        raise RuntimeError(f"{slug} must define exactly two verified neighboring city slugs")
    city_names = dict(CITY_ORDER)
    neighbor_links = "".join(
        f'<a href="/boat-detailing-{neighbor_slug}/">Boat detailing in {escape(neighbor_city)}</a>'
        for neighbor_slug, neighbor_city in ((item, city_names[item]) for item in data["neighbors"])
    )

    body_html = "".join(f"<p>{escape(paragraph)}</p>" for paragraph in data["local_body"])
    note_items = "".join(
        f"<div><h3>{escape(name)}</h3><p>{escape(text)}</p></div>" for name, text in data["local_notes"]
    )
    local_block = (
        f'<section class="pw-citylocal pw-citystory pw-section pw-wrap"><div><div class="pw-kicker pw-eyebrow pw-muted">Boats in {escape(city)}</div>'
        f'<h2>{escape(data["local_heading"])}</h2>{body_html}</div>'
        f'<div class="pw-citynotes">{note_items}</div></section>'
    )

    faqs = [*data["faqs"], *CITY_SHARED_FAQS]
    faq_items = "".join(
        f'<details class="pw-cityfaqitem"><summary>{escape(question)}</summary><p>{escape(answer)}</p></details>'
        for question, answer in faqs
    )
    faq_block = (
        '<section class="pw-cityfaq pw-section pw-wrap"><div><div class="pw-kicker pw-eyebrow pw-muted">Good to know</div>'
        f'<h2>Questions from<br> boat owners.</h2></div><div>{faq_items}</div></section>'
    )
    faq_data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": question, "acceptedAnswer": {"@type": "Answer", "text": answer}}
            for question, answer in faqs
        ],
    }
    faq_schema = f'<script type="application/ld+json">{json.dumps(faq_data, separators=(",", ":"))}</script>\n'

    business_schema = {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "@id": f"{canonical_url}#business",
        "name": "Propwash Marine Detailing",
        "url": canonical_url,
        "telephone": "+1-561-291-8554",
        "areaServed": city,
        "sameAs": ["https://instagram.com/propwashmarine", "https://nextdoor.com/page/propwash-marine-detailing-boca-raton-fl/"],
    }
    breadcrumb_schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": city, "item": canonical_url},
        ],
    }
    hero_image = data["hero_image"]
    return render_tokens(
        CITY_TEMPLATE.read_text(),
        {
            "TITLE": escape(data["title"]),
            "META_DESCRIPTION": escape(data["meta_description"]),
            "CANONICAL_URL": canonical_url,
            "HERO_ABSOLUTE_URL": f"{BASE_URL}/{hero_image}",
            "HERO_SRC": f"../{hero_image}",
            "CITY": escape(city),
            "COUNTY": escape(data["county"]),
            "INTRO_HTML": intro_html,
            "LOCAL_BLOCK": local_block,
            "FAQ_BLOCK": faq_block,
            "FAQ_SCHEMA": faq_schema,
            "SERVICES_HTML": services_html,
            "STEPS_HTML": steps_html,
            "NEIGHBOR_LINKS": neighbor_links,
            "CTA_TITLE": escape(data["cta_title"]),
            "CTA_BODY": escape(data["cta_body"]),
            "SHARED_STYLES": shared_styles,
            "FOOTER_AREA": footer_area,
            "BUSINESS_SCHEMA": json.dumps(business_schema, separators=(",", ":")),
            "BREADCRUMB_SCHEMA": json.dumps(breadcrumb_schema, separators=(",", ":")),
        },
    )


def render_membership_page(shared_styles: str) -> str:
    canonical_url = f"{BASE_URL}/membership/"
    city_names = dict(CITY_ORDER)
    city_links_html = "\n".join(
        f'          <a href="/boat-detailing-{slug}/">{escape(city)}</a>'
        for slug, city in ((item, city_names[item]) for item, _ in CITY_ORDER)
    )
    business_schema = {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "@id": f"{canonical_url}#business",
        "name": "Propwash Marine Detailing",
        "url": canonical_url,
        "telephone": "+1-561-291-8554",
        "areaServed": ["Stuart", "Boca Raton", "Fort Lauderdale"],
        "sameAs": ["https://instagram.com/propwashmarine", "https://nextdoor.com/page/propwash-marine-detailing-boca-raton-fl/"],
    }
    breadcrumb_schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Membership", "item": canonical_url},
        ],
    }
    faq_schema = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": "What is included in a boat detailing membership?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "Every Propwash membership includes recurring exterior washes and salt rinses on the schedule you set, with photos after every visit. Gold and Platinum add a complete Full Detail every month, and Platinum adds Trip Ready prep and between-visit care.",
                },
            },
            {
                "@type": "Question",
                "name": "How much does a boat detailing membership cost?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "Every plan is custom quoted based on the boat's length, condition and how it is used. Contact us at (561) 291-8554 for a free quote.",
                },
            },
            {
                "@type": "Question",
                "name": "What is the difference between Silver, Gold and Platinum?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": "Silver keeps the boat clean with recurring washes. Gold adds a monthly Full Detail and priority scheduling. Platinum is invite-only and adds Trip Ready prep, between-visit washdowns and top scheduling priority.",
                },
            },
        ],
    }
    hero_image = "assets/v4/memberGold.webp"
    return render_tokens(
        MEMBERSHIP_TEMPLATE.read_text(),
        {
            "TITLE": escape("Boat Detailing Membership Plans | Propwash Marine Detailing"),
            "META_DESCRIPTION": escape("Recurring boat detailing membership plans in South Florida — Silver, Gold and Platinum. Washes, monthly Full Details and Trip Ready care, custom quoted for your boat."),
            "CANONICAL_URL": canonical_url,
            "OG_TITLE": escape("Boat Detailing Membership Plans | Propwash Marine"),
            "OG_DESCRIPTION": escape("Silver, Gold and Platinum plans for boats that get used. South Florida, dockside."),
            "HERO_ABSOLUTE_URL": f"{BASE_URL}/{hero_image}",
            "CITY_LINKS_HTML": city_links_html,
            "SHARED_STYLES": shared_styles,
            "FOOTER_AREA": footer_area,
            "BUSINESS_SCHEMA": json.dumps(business_schema, separators=(",", ":")),
            "BREADCRUMB_SCHEMA": json.dumps(breadcrumb_schema, separators=(",", ":")),
            "FAQ_SCHEMA": json.dumps(faq_schema, separators=(",", ":")),
        },
    )


def render_legal_page(
    slug: str,
    page: dict[str, str],
    shared_styles: str,
    shared_header: str,
    shared_mobile_nav: str,
    shared_footer: str,
) -> str:
    legal_content = (LEGAL_CONTENT / f"{slug}.html").read_text()
    canonical_url = f"{BASE_URL}/{slug}"
    legal_css = """
html{background:#0A1A2F;-webkit-text-size-adjust:100%}
body{margin:0;background:#0A1A2F;overflow-x:hidden}
#pw-redesign-v3{width:100%;min-height:100vh}
#pw-redesign-v3 .pw-nav{background:#0A1A2F}
#pw-redesign-v3 .pw-legal-body{background:#F4F8FC;color:#1A2635;padding:0 4.5%;color-scheme:light}
#pw-redesign-v3 main.wrap{width:min(100%,840px);margin:0 auto;padding:76px 0 104px;font-size:17px;line-height:1.78}
#pw-redesign-v3 main.wrap h1{font-size:clamp(46px,7.1cqw,76px);font-weight:600;line-height:1;letter-spacing:-.025em;color:#0A1A2F;margin:0 0 12px;text-wrap:balance}
#pw-redesign-v3 main.wrap .updated{color:#5B6B7D;font-size:12px;letter-spacing:.08em;text-transform:uppercase;margin:0}
#pw-redesign-v3 main.wrap .policy-nav{display:flex;gap:0;flex-wrap:wrap;margin:35px 0 42px;border-top:1px solid #B9C8D8;border-bottom:1px solid #B9C8D8}
#pw-redesign-v3 main.wrap .policy-nav a{display:inline-flex;align-items:center;min-height:48px;padding:9px 18px;border-right:1px solid #B9C8D8;color:#33465B;font-size:11px;font-weight:600;letter-spacing:.055em;text-transform:uppercase;transition:background .2s,color .2s}
#pw-redesign-v3 main.wrap .policy-nav a:hover{background:#DDEAF7;color:#0A1A2F}
#pw-redesign-v3 main.wrap .policy-nav a.current{background:#0A1A2F;color:#F4F8FC}
#pw-redesign-v3 main.wrap .intro{margin:0 0 50px;padding:24px 28px;border-left:4px solid #1E90FF;background:#E8F1FA;color:#26384B;font-size:18px;line-height:1.75}
#pw-redesign-v3 main.wrap h2{display:flex;align-items:baseline;gap:14px;margin:48px 0 16px;padding-bottom:11px;border-bottom:1px solid #C7D3DF;color:#0A1A2F;font-size:25px;font-weight:500;line-height:1.25;letter-spacing:.005em;text-transform:uppercase;text-wrap:balance}
#pw-redesign-v3 main.wrap h2 .num{flex:0 0 auto;color:#1E90FF;font-size:14px;letter-spacing:.08em}
#pw-redesign-v3 main.wrap p{margin:0 0 17px;text-wrap:pretty}
#pw-redesign-v3 main.wrap ul{margin:0 0 23px;padding-left:25px}
#pw-redesign-v3 main.wrap li{margin:0 0 9px;padding-left:4px}
#pw-redesign-v3 main.wrap strong{color:#0A1A2F;font-weight:600}
#pw-redesign-v3 main.wrap a{color:#0867BC;text-decoration:underline;text-decoration-color:#1E90FF66;text-underline-offset:3px}
#pw-redesign-v3 main.wrap a:hover{color:#034D91;text-decoration-color:#034D91}
#pw-redesign-v3 main.wrap .callout{margin:0 0 22px;padding:24px 28px;border:1px solid #B9D8F7;background:#E8F1FA}
#pw-redesign-v3 .pw-footer{margin:0}
#pw-redesign-v3 .pw-footer-tagline{color:#F4F8FC;font-family:Oswald,'Arial Narrow',Arial,sans-serif;font-size:18px;line-height:1.3;text-transform:uppercase}
@container(max-width:700px){#pw-redesign-v3 main.wrap{padding:52px 0 75px;font-size:16px;line-height:1.72}#pw-redesign-v3 main.wrap h1{font-size:44px}#pw-redesign-v3 main.wrap .policy-nav{display:grid;grid-template-columns:1fr;margin:27px 0 34px}#pw-redesign-v3 main.wrap .policy-nav a{border-right:0;border-bottom:1px solid #B9C8D8;padding:8px 14px}#pw-redesign-v3 main.wrap .policy-nav a:last-child{border-bottom:0}#pw-redesign-v3 main.wrap .intro{padding:20px 19px;margin-bottom:40px;font-size:16px}#pw-redesign-v3 main.wrap h2{margin-top:40px;font-size:22px}#pw-redesign-v3 main.wrap .callout{padding:20px 19px}}
@container(max-width:430px){#pw-redesign-v3 .pw-logo .pw-brandmark{display:block}#pw-redesign-v3 .pw-footerlinks{font-size:12px}}
@media print{#pw-redesign-v3 .pw-nav,#pw-redesign-v3 .pw-mobilemenu,#pw-redesign-v3 .pw-footer,#pw-redesign-v3 main.wrap .policy-nav{display:none!important}#pw-redesign-v3 .pw-legal-body{background:#fff;padding:0}#pw-redesign-v3 main.wrap{width:100%;padding:0;color:#000}}
"""
    menu_script = """
const menuButton=document.getElementById('pw-menu');
const mobileMenu=document.getElementById('pw-mobilemenu');
if(menuButton&&mobileMenu){menuButton.addEventListener('click',()=>{const open=mobileMenu.hidden;mobileMenu.hidden=!open;menuButton.setAttribute('aria-expanded',String(open));menuButton.textContent=open?'Close −':'Menu +';});}
"""
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(page["title"])}</title>
<meta name="description" content="{escape(page["description"])}">
<link rel="canonical" href="{canonical_url}">
<meta name="theme-color" content="#0A1A2F">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="icon" href="/assets/logo/favicon.ico" sizes="any">
<link rel="icon" href="/assets/logo/favicon-32x32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="/assets/logo/apple-touch-icon.png" sizes="180x180">
<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@400;500;600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>{shared_styles}{legal_css}</style>
</head>
<body>
<div id="pw-redesign-v3">
{shared_header}
{shared_mobile_nav}
<div class="pw-legal-body">
{legal_content}
</div>
{shared_footer}
</div>
<script>{menu_script}</script>
</body>
</html>
'''


source = TEMPLATE.read_text()
head_links = re.search(r"<head>([\s\S]*?)</head>", source).group(1).strip()
styles = re.search(r"<style>([\s\S]*?)</style>", source).group(1)
shared_header = re.search(r'<header class="pw-nav pw-wrap">[\s\S]*?</header>', source).group(0)
shared_mobile_nav = re.search(r'<nav class="pw-mobilemenu"[\s\S]*?</nav>', source).group(0)
shared_footer = re.search(r'<footer class="pw-footer pw-wrap">[\s\S]*?</footer>', source).group(0)
for old, new in (
    ('data-pw-img="brandmark"', 'src="/assets/logo/brandmark.png"'),
    ('data-pw-img="wordmark"', 'src="/assets/logo/wordmark.png"'),
):
    shared_header = shared_header.replace(old, new)
    shared_footer = shared_footer.replace(old, new)
shared_header = re.sub(r'href="#([^"]+)"', r'href="/#\1"', shared_header).replace('href="/#pw-top"', 'href="/"')
shared_mobile_nav = re.sub(r'href="#([^"]+)"', r'href="/#\1"', shared_mobile_nav)
shared_footer = re.sub(r'href="#([^"]+)"', r'href="/#\1"', shared_footer)
shared_footer = shared_footer.replace('href="/#dP"', 'href="#dP"').replace('href="/#dW"', 'href="#dW"')
shared_footer = shared_footer.replace(
    "Run hard. Look right. / V4 design concept for approval",
    "Run hard. Look right. / South Florida Dockside Detailing",
)
shared_footer = require_replace(
    shared_footer,
    '<p>Mobile and dockside detailing for boats that run hard. Based in Boca Raton, Florida.</p>',
    '<p>Mobile and dockside detailing for boats that run hard. Based in Boca Raton, Florida.</p><p class="pw-footer-tagline">Salt never sleeps. Neither do we.</p>',
)
markup_start = source.index('<div id="pw-redesign-v3">')
markup_end = source.index("<script>", markup_start)
markup = source[markup_start:markup_end].strip()
script = re.search(r"<script>([\s\S]*?)</script>", source).group(1)

if OUT.exists() and MEDIA_AVAILABLE:
    shutil.rmtree(OUT)
OUT.mkdir(parents=True, exist_ok=True)
(ROOT / "assets" / "logo").mkdir(parents=True, exist_ok=True)
(ROOT / "assets" / "video").mkdir(parents=True, exist_ok=True)

if MEDIA_AVAILABLE:
    if not (ROOT / "assets" / "logo" / "brandmark.png").exists():
        shutil.copy2(MEDIA / "L01.png", ROOT / "assets" / "logo" / "brandmark.png")
    if not (ROOT / "assets" / "logo" / "wordmark.png").exists():
        shutil.copy2(MEDIA / "L02.png", ROOT / "assets" / "logo" / "wordmark.png")
    shutil.copy2(MEDIA / "H01.mp4", ROOT / "assets" / "video" / "hero-v4.mp4")

image_sources = {
    "hero": MEDIA / "H02.jpg",
    "signature": DERIVED / "signature.png",
    "detailMain": MEDIA / "S02.jpeg",
    "detailBright": MEDIA / "S02 Brightwork.jpg",
    "detailHatch": DERIVED / "hatch.png",
    "detailInterior": MEDIA / "S02 interior.jpg",
    "detailSeats": MEDIA / "S02 Seats.jpg",
    "detailTop": DERIVED / "hardtop.png",
    "detailTower": MEDIA / "DSC04465 copy.jpg",
    "wax": DERIVED / "wax.jpg",
    "compound": MEDIA / "S04 copy.JPG",
    "ceramic": MEDIA / "S05.jpg",
    "plans": MEDIA / "New Maintenance Plan Photo.JPG",
    "memberSilver": MEDIA / "M01.jpg",
    "memberGold": DERIVED / "member-gold.png",
    "memberPlatinum": MEDIA / "M03.jpg",
    "dashboard": DERIVED / "owner-portal.png",
    "covers": MEDIA / "Covers.jpg",
    "gallery1": MEDIA / "G01.jpg",
    "gallery2": MEDIA / "G02.png",
    "gallery3": MEDIA / "G03.jpeg",
    "gallery4": DERIVED / "shiny-console.png",
    "blog1": MEDIA / "B01.jpg",
    "blog2": MEDIA / "B02.png",
    "blog3": MEDIA / "B03.JPG",
}

asset_urls = {
    "brandmark": "assets/logo/brandmark.png",
    "wordmark": "assets/logo/wordmark.png",
    "video": "assets/video/hero-v4.mp4",
}

for key, path in image_sources.items():
    legacy_name = "hero-poster.webp" if key == "hero" else f"{key}.webp"
    legacy = ROOT / "assets" / "v3" / legacy_name
    if key not in {"plans", "gallery4", "wax"} and legacy.exists():
        filename = legacy_name
        shutil.copy2(legacy, OUT / filename)
    elif MEDIA_AVAILABLE and path.exists():
        filename = f"{key}.jpg"
        save_image(path, OUT / filename, 1800 if key == "plans" else 2200, 82)
    else:
        # Media drive absent: reuse the asset already committed under assets/v4.
        candidates = (
            ["hero-poster.webp"] if key == "hero" else [f"{key}.webp", f"{key}.jpg"]
        )
        filename = next((name for name in candidates if (OUT / name).exists()), None)
        if filename is None:
            raise RuntimeError(
                f"No committed asset for '{key}' and the media drive is unavailable"
            )
    asset_urls[key] = f"assets/v4/{filename}"

markup = require_replace(
    markup,
    '<div class="pw-reviewbar"><span>MOCKUP V4 / FINAL CONTENT REVIEW</span><div class="pw-reviewactions"><button class="pw-motion" id="pw-motion" type="button" aria-pressed="true"><span>◉</span> Motion on</button><button class="pw-motion" id="pw-preview-confirmation" type="button">Preview confirmation</button></div></div>',
    '<button class="pw-motion" id="pw-motion" type="button" aria-pressed="true" hidden><span>◉</span> Motion on</button><button class="pw-motion" id="pw-preview-confirmation" type="button" hidden>Preview confirmation</button>',
)
markup = markup.replace("preload=\"auto\"", "preload=\"metadata\"")
markup = markup.replace("Run hard. Look right. / V4 design concept for approval", "Run hard. Look right. / South Florida Dockside Detailing")

def city_chip(slug: str, city: str) -> str:
    homebase = ' class="pw-homebase"' if slug == "boca-raton" else ""
    return f'<a href="/boat-detailing-{slug}/"><strong{homebase}>{escape(city)}</strong><small>{escape(CITY_DATA[slug]["county"])}</small></a>'


city_location_links = "".join(city_chip(slug, city) for slug, city in CITY_ORDER)
markup = require_replace(markup, "<!-- PW_CITY_LINKS -->", city_location_links)
markup = require_replace(markup, "<!-- PW_PORTAL_DEMO -->", portal_demo_markup())
# The service area lives in the footer: legal pages get it through shared_footer, the other
# subpages through {{FOOTER_AREA}}. Off the homepage the quote button becomes a plain link.
shared_footer = require_replace(shared_footer, "<!-- PW_CITY_LINKS -->", city_location_links)
shared_footer = require_replace(
    shared_footer,
    '<button class="pw-textlink" type="button" data-quote="Check my location">Tell us where your boat sits </button>',
    '<a class="pw-textlink" href="/#pw-quote">Tell us where your boat sits </a>',
)
footer_area = re.search(r'<div class="pw-footerarea" id="pw-area">.*?</nav></div>', shared_footer, re.S).group(0)

markup = require_replace(
    markup,
    '</footer></div>\n<section id="pw-membership-page"',
    '</footer><nav class="pw-mobileactions" aria-label="Quick actions"><a href="tel:+15612918554">Call</a><a href="https://propwash.base44.app/login" target="_blank" rel="noopener">Client login</a><a href="#pw-quote">Get a free quote</a></nav></div>\n<section id="pw-membership-page"',
)

markup = require_replace(
    markup,
    '<form id="pw-quote-form" class="pw-form">',
    '<form id="pw-quote-form" class="pw-form" name="quote-request" method="POST" action="/thank-you.html" data-netlify="true" netlify-honeypot="bot-field" enctype="multipart/form-data"><input type="hidden" name="form-name" value="quote-request"><label class="pw-hp" aria-hidden="true">Leave this field empty<input name="bot-field" tabindex="-1" autocomplete="off"></label>',
)
markup = require_replace(
    markup,
    '<button class="pw-cta" id="pw-preview-request" type="button">Preview request </button>',
    '<button class="pw-cta" id="pw-preview-request" type="submit">Get my free quote</button>',
)
markup = markup.replace(
    'FORM PREVIEW / Nothing is sent or saved. Try the flow with sample details. For same-day or urgent requests, call us.',
    'Send the request and we will follow up with the right scope for your boat. For same-day or urgent work, call us.',
)
markup = markup.replace('Quote flow preview', 'Quote request').replace('This is a design preview. Nothing has been sent.', 'Your request is ready to submit.')
markup = markup.replace('MOCKUP / No request was sent', 'Propwash Marine Detailing')

markup = require_replace(
    markup,
    '<form id="pw-member-form" class="pw-memberform pw-wrap">',
    '<form id="pw-member-form" class="pw-memberform pw-wrap" name="membership-inquiry" method="POST" action="/thank-you.html" data-netlify="true" netlify-honeypot="bot-field"><input type="hidden" name="form-name" value="membership-inquiry"><input type="hidden" id="pw-member-plan" name="membership_plan" value="Platinum"><label class="pw-hp" aria-hidden="true">Leave this field empty<input name="bot-field" tabindex="-1" autocomplete="off"></label>',
)
markup = markup.replace('Inquiry preview', 'Membership inquiry').replace('This design preview sends and stores nothing.', 'Your membership request is ready to submit.')
member_names = {
    "pw-member-length": "boat_length",
    "pw-member-make": "make_model",
    "pw-member-location": "boat_location",
    "pw-member-storage": "storage",
    "pw-member-cadence": "wash_cadence",
    "pw-member-goals": "care_goals",
    "pw-member-first": "first_name",
    "pw-member-last": "last_name",
    "pw-member-phone": "phone",
    "pw-member-email": "email",
    "pw-member-source": "referral_source",
    "pw-member-notes": "notes",
}
for field_id, field_name in member_names.items():
    markup = re.sub(rf'(id="{re.escape(field_id)}")(?![^>]*\bname=)', rf'\1 name="{field_name}"', markup)

markup = require_replace(
    markup,
    '<button class="pw-cta" id="pw-member-preview" type="button">Preview inquiry </button>',
    '<button class="pw-cta" id="pw-member-preview" type="submit">Request membership</button>',
)

script = script.replace("const assets=__PW_ASSETS__;", "const assets=" + json.dumps(asset_urls, separators=(",", ":")) + ";")
script = script.replace(
    "root.querySelectorAll('[data-pw-img]').forEach(img=>{img.src=assets[img.dataset.pwImg];});",
    "root.querySelectorAll('[data-pw-img]').forEach(img=>{img.src=assets[img.dataset.pwImg];img.decoding='async';if(!img.closest('.pw-v2hero')&&!img.closest('.pw-logo'))img.loading='lazy';});",
)



old_quote = """function completePreview(){if(!form.reportValidity())return;const request=byId('pw-interest').value;byId('pw-request-summary').textContent=byId('pw-length').value+' ft boat · '+request+'. Your boat details and contact information would accompany this request.';showDone(true);}
byId('pw-preview-request').addEventListener('click',completePreview);
form.addEventListener('submit',e=>{e.preventDefault();completePreview();});"""
new_quote = """function pwVal(f,n){const el=f.querySelector('[name="'+n+'"]');return el&&typeof el.value==='string'?el.value.trim():'';}
function pwIntake(formEl,payload,send,onOk){const label=send.firstChild.textContent;const data=new FormData(formEl);const old=formEl.querySelector('.pw-intake-error');if(old)old.remove();send.disabled=true;send.firstChild.textContent='Sending ';const backup=fetch('/',{method:'POST',body:data}).catch(()=>{});const saved=fetch('/.netlify/functions/lead-intake',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...payload,attribution:window.pwLeadSource?window.pwLeadSource():null})}).then(r=>r.ok?r.json():null).then(d=>!!(d&&d.ok===true)).catch(()=>false);Promise.all([saved,Promise.race([backup,new Promise(r=>setTimeout(r,4000))])]).then(([ok])=>{if(ok){onOk();return;}send.disabled=false;send.firstChild.textContent=label;const p=document.createElement('p');p.className='pw-formnote pw-formerror pw-intake-error';p.setAttribute('role','alert');p.textContent='Something went wrong — call or text us at (561) 291-8554.';send.parentNode.after(p);});}
form.addEventListener('submit',e=>{e.preventDefault();if(!form.reportValidity())return;const photo=byId('pw-photo');pwIntake(form,{type:'quote',company:pwVal(form,'bot-field'),boatLength:pwVal(form,'length'),makeModel:pwVal(form,'make'),boatLocation:pwVal(form,'location'),serviceInterest:pwVal(form,'service'),firstName:pwVal(form,'firstName'),lastName:pwVal(form,'lastName'),phone:pwVal(form,'phone'),email:pwVal(form,'email'),referralSource:pwVal(form,'source'),cardCode:pwVal(form,'cardCode'),notes:pwVal(form,'notes'),photoAttached:!!(photo&&photo.files&&photo.files.length),formSource:'home'},byId('pw-preview-request'),()=>{location.href='/thank-you.html';});});"""
script = require_replace(script, old_quote, new_quote)

old_member = """byId('pw-member-next').addEventListener('click',()=>{if([...byId('pw-member-step1').querySelectorAll('input,select,textarea')].every(el=>el.reportValidity()))memberStep(2);});byId('pw-member-prev').addEventListener('click',()=>memberStep(1));byId('pw-member-preview').addEventListener('click',()=>{if([...byId('pw-member-step2').querySelectorAll('input,select,textarea')].every(el=>el.reportValidity()))memberStep(3);});byId('pw-member-restart').addEventListener('click',()=>memberStep(1));byId('pw-member-form').addEventListener('submit',e=>e.preventDefault());"""
new_member = """byId('pw-member-next').addEventListener('click',()=>{if([...byId('pw-member-step1').querySelectorAll('input,select,textarea')].every(el=>el.reportValidity()))memberStep(2);});byId('pw-member-prev').addEventListener('click',()=>memberStep(1));byId('pw-member-restart').addEventListener('click',()=>memberStep(1));byId('pw-member-form').addEventListener('submit',e=>{e.preventDefault();const mf=byId('pw-member-form');if(!byId('pw-member-step1').hidden){byId('pw-member-next').click();return;}const valid=[...byId('pw-member-step2').querySelectorAll('input,select,textarea')].every(el=>el.reportValidity());if(!valid)return;byId('pw-member-plan').value=byId('pw-member-selected').textContent;byId('pw-member-step1').querySelectorAll('input,select,textarea').forEach(el=>el.disabled=false);pwIntake(mf,{type:'invite',company:pwVal(mf,'bot-field'),membershipPlan:pwVal(mf,'membership_plan'),boatLength:pwVal(mf,'boat_length'),makeModel:pwVal(mf,'make_model'),boatLocation:pwVal(mf,'boat_location'),storage:pwVal(mf,'storage'),washCadence:pwVal(mf,'wash_cadence'),careGoals:pwVal(mf,'care_goals'),firstName:pwVal(mf,'first_name'),lastName:pwVal(mf,'last_name'),phone:pwVal(mf,'phone'),email:pwVal(mf,'email'),referralSource:pwVal(mf,'referral_source'),notes:pwVal(mf,'notes'),formSource:'home'},byId('pw-member-preview'),()=>{location.href='/thank-you.html';});});"""
script = require_replace(script, old_member, new_member)

live_css = """
html{scroll-behavior:smooth;background:#0A1A2F}
body{margin:0;background:#0A1A2F;overflow-x:hidden}
#pw-redesign-v3{width:100%;min-height:100vh}
#pw-redesign-v3 .pw-hp{position:absolute!important;width:1px!important;height:1px!important;overflow:hidden!important;clip:rect(0 0 0 0)!important;white-space:nowrap!important}
#pw-redesign-v3 .pw-v2hero .pw-nav{position:relative;z-index:3}
#pw-redesign-v3 .pw-cta:disabled{opacity:.7;cursor:wait;transform:none}
#pw-redesign-v3 .pw-formerror{color:#F5A623}
#pw-redesign-v3 .pw-metal{overflow:hidden;isolation:isolate;transform-style:preserve-3d}
#pw-redesign-v3 .pw-metal:before{pointer-events:none}
#pw-redesign-v3 .pw-metal[aria-pressed=true]{box-shadow:0 17px 46px rgba(0,0,0,.22),inset 0 1px rgba(255,255,255,.2)}
#pw-redesign-v3 .pw-mobileactions{display:none}
@container(max-width:700px){
 #pw-redesign-v3 #pw-home-view{padding-bottom:62px}
 #pw-redesign-v3 .pw-mobileactions{position:fixed;z-index:50;display:grid;grid-template-columns:.72fr 1fr 1.2fr;left:0;right:0;bottom:0;min-height:58px;background:#081728F5;border-top:1px solid #4A6077;box-shadow:0 -12px 30px rgba(1,9,18,.3);backdrop-filter:blur(13px)}
 #pw-redesign-v3 .pw-mobileactions a{display:grid;place-items:center;min-height:58px;padding:8px 6px;border-right:1px solid #344A61;color:#E9F2FA;font-size:10px;font-weight:600;letter-spacing:.07em;text-transform:uppercase;text-align:center}
 #pw-redesign-v3 .pw-mobileactions a:last-child{border-right:0;background:#2F91E8;color:#07192D}
}
"""

faq_schema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    "mainEntity": [
        {"@type": "Question", "name": "Do I need to be there?", "acceptedAnswer": {"@type": "Answer", "text": "No. Give us access and we handle it. Photos land in your Owner Portal after the visit."}},
        {"@type": "Question", "name": "How long does a Full Detail take?", "acceptedAnswer": {"@type": "Answer", "text": "Timing depends on length, condition and the work needed. We confirm the schedule when we quote the boat."}},
        {"@type": "Question", "name": "Wax or ceramic?", "acceptedAnswer": {"@type": "Answer", "text": "The right choice depends on the boat's finish, use and maintenance plan. Surface preparation comes first."}},
        {"@type": "Question", "name": "How often should we schedule a wash?", "acceptedAnswer": {"@type": "Answer", "text": "We match the cadence to how the boat is stored and used. Silver offers weekly, bi-weekly or monthly washes. Gold and Platinum offer a custom cadence."}},
    ],
}

business_schema = {
    "@context": "https://schema.org",
    "@type": "LocalBusiness",
    "@id": "https://propwashmarine.com/#business",
    "name": "Propwash Marine Detailing",
    "description": "Mobile and dockside boat detailing across South Florida.",
    "url": "https://propwashmarine.com/",
    "telephone": "+1-561-291-8554",
    "image": "https://propwashmarine.com/assets/v4/hero-poster.webp",
    "areaServed": ["Stuart", "Boca Raton", "Fort Lauderdale"],
    "sameAs": ["https://instagram.com/propwashmarine", "https://nextdoor.com/page/propwash-marine-detailing-boca-raton-fl/"],
}

document = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mobile Boat Detailing Services in South Florida | Propwash</title>
<meta name="description" content="Dockside boat detailing from Stuart to Fort Lauderdale. Captain's Washes, Full Details, correction, wax, ceramic coating and recurring maintenance plans.">
<link rel="canonical" href="https://propwashmarine.com/">
<meta name="theme-color" content="#0A1A2F">
<meta property="og:type" content="website">
<meta property="og:title" content="Mobile Boat Detailing Services in South Florida | Propwash">
<meta property="og:description" content="Salt never sleeps. Neither do we. Dockside boat detailing from Stuart to Fort Lauderdale.">
<meta property="og:image" content="https://propwashmarine.com/assets/v4/hero-poster.webp">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
{head_links}
<style>{styles}{live_css}</style>
{portal_demo_head()}
<script type="application/ld+json">{json.dumps(business_schema, separators=(",", ":"))}</script>
<script type="application/ld+json">{json.dumps(faq_schema, separators=(",", ":"))}</script>
</head>
<body>
{markup}
<script>{script}</script>
</body>
</html>
'''

(ROOT / "index.html").write_text(document)

def render_services_page(shared_styles: str) -> str:
    canonical_url = f"{BASE_URL}/services/"
    services = [
        ("Captain's Wash", "A thorough exterior wash and salt rinse — hull sides, deck, glass, non-skid and rails, dried down by hand. The baseline that keeps salt and grime from setting in between bigger jobs."),
        ("Full Detail", "The complete reset: wash, then brightwork, rust and mild stain removal, hatch lips, compartments, seats and interior. Where most boats start before going onto a plan."),
        ("Wax Protection", "A Full Detail followed by machine-applied wax for added gloss and a real layer of protection. Best for a finish that is already in good shape and needs to stay that way."),
        ("Compound + Polish", "Oxidation removal for gelcoat that has gone dull or chalky. We take the oxidation and light scratches off by machine, then polish until the shine comes back. Wax or ceramic goes on after that."),
        ("Ceramic Coating", "A longer-lasting ceramic layer over corrected gelcoat for serious gloss, easier washing and months of protection. Prep is matched to the boat — we never coat over oxidation or wax."),
        ("Teak Care", "Cleaning, brightening and finishing for teak decks and accents so the wood stays protected and warm instead of graying out."),
        ("Interior Deep Cleaning", "Seats, headliners, compartments, coolers and cabin surfaces cleaned and conditioned, with attention to the spots that trap moisture and odor."),
        ("Trip Ready Prep", "Before a trip we get the boat show-ready — exterior wiped down, glass cleared, canvas handled and cabin set — so you step on and go."),
    ]
    steps = [
        ("Tell us the boat", "Send the length, where it sits and what you are after. Photos help but are not required."),
        ("We quote the scope", "We recommend the right work and put a price in writing, matched to the boat's condition and how it is used."),
        ("We come to the boat", "Mobile and dockside from Stuart to Fort Lauderdale — your Slip, lift, trailer or driveway."),
        ("You see the results", "Photos after every visit, and a plan to keep it that way if you want recurring care."),
    ]
    services_html = "".join(
        f'<article class="pw-cityservice"><span>{i:02d}</span><h3>{escape(name)}</h3><p>{escape(desc)}</p></article>'
        for i, (name, desc) in enumerate(services, 1)
    )
    steps_html = "".join(
        f'<article class="pw-citystep"><span>{i:02d}</span><h3>{escape(name)}</h3><p>{escape(desc)}</p></article>'
        for i, (name, desc) in enumerate(steps, 1)
    )
    business_schema = {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "@id": f"{canonical_url}#business",
        "name": "Propwash Marine Detailing",
        "url": canonical_url,
        "telephone": "+1-561-291-8554",
        "areaServed": ["Stuart", "Boca Raton", "Fort Lauderdale"],
        "sameAs": ["https://instagram.com/propwashmarine", "https://nextdoor.com/page/propwash-marine-detailing-boca-raton-fl/"],
    }
    breadcrumb_schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Services", "item": canonical_url},
        ],
    }
    service_schema = {
        "@context": "https://schema.org",
        "@type": "OfferCatalog",
        "name": "Boat detailing services",
        "itemListElement": [
            {"@type": "Offer", "itemOffered": {"@type": "Service", "name": name, "description": desc}}
            for name, desc in services
        ],
    }
    return render_tokens(
        (ROOT / "src" / "services-template.html").read_text(),
        {
            "SHARED_STYLES": shared_styles,
            "FOOTER_AREA": footer_area,
            "SERVICES_HTML": services_html,
            "STEPS_HTML": steps_html,
            "BUSINESS_SCHEMA": json.dumps(business_schema, separators=(",", ":")),
            "BREADCRUMB_SCHEMA": json.dumps(breadcrumb_schema, separators=(",", ":")),
            "SERVICE_SCHEMA": json.dumps(service_schema, separators=(",", ":")),
        },
    )


def render_gallery_page(shared_styles: str) -> str:
    canonical_url = f"{BASE_URL}/gallery/"
    items = [
        ("gallery1", "Dockside ready", "Glossy boat hull reflecting the waterfront at the dock"),
        ("detailTower", "Deck to tower", "Polished hardtop and tower on a center console boat"),
        ("gallery3", "Brightwork in focus", "Restored brightwork and polished stainless on a boat"),
        ("wax", "Machine-applied protection", "Machine-applying wax to a boat hull"),
        ("detailSeats", "Seats ready to ride", "Cleaned and conditioned boat seats and cushions"),
        ("gallery4", "Console clarity", "Clean boat helm with polished stainless catching the light"),
        ("detailInterior", "Inside counts", "Detailed boat interior and cabin surfaces"),
        ("ceramic", "Ceramic gloss", "Ceramic-coated boat hull with deep gloss and reflection"),
        ("detailMain", "The complete reset", "Boat after a complete Full Detail"),
    ]
    gallery_html = "".join(
        f'<figure class="pw-galleryitem"><img src="../{asset_urls[key]}" alt="{escape(alt)}" loading="lazy"><figcaption>{escape(cap)}</figcaption></figure>'
        for key, cap, alt in items
    )
    hero_src = "../" + asset_urls["detailTower"]
    business_schema = {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "@id": f"{canonical_url}#business",
        "name": "Propwash Marine Detailing",
        "url": canonical_url,
        "telephone": "+1-561-291-8554",
        "areaServed": ["Stuart", "Boca Raton", "Fort Lauderdale"],
        "sameAs": ["https://instagram.com/propwashmarine", "https://nextdoor.com/page/propwash-marine-detailing-boca-raton-fl/"],
    }
    breadcrumb_schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Gallery", "item": canonical_url},
        ],
    }
    return render_tokens(
        (ROOT / "src" / "gallery-template.html").read_text(),
        {
            "SHARED_STYLES": shared_styles,
            "FOOTER_AREA": footer_area,
            "GALLERY_HTML": gallery_html,
            "HERO_SRC": hero_src,
            "HERO_ABSOLUTE_URL": f"{BASE_URL}/{asset_urls['detailTower']}",
            "BUSINESS_SCHEMA": json.dumps(business_schema, separators=(",", ":")),
            "BREADCRUMB_SCHEMA": json.dumps(breadcrumb_schema, separators=(",", ":")),
        },
    )


def render_faq_page(shared_styles: str) -> str:
    canonical_url = f"{BASE_URL}/faq/"
    faqs = [
        ("What areas do you serve?", "We're based in Boca Raton and work mobile and dockside from Stuart down to Fort Lauderdale — your Slip, lift, trailer or driveway. Just outside that stretch? Ask us and we'll let you know."),
        ("Do you come to my boat?", "Yes. We're a mobile and dockside service, so we bring everything to wherever the boat sits. You don't need to haul it anywhere."),
        ("Do I need to be there?", "No, as long as we have access to the boat and water/power where needed. Many clients leave a key or gate code and we send photos when we're done."),
        ("How much does it cost?", "Every job is quoted to the boat — its length, condition and how it's used all move the number. Tell us about the boat and we'll put a price in writing. Quotes are free."),
        ("How do I get a quote?", "Send the boat's length, where it sits and what you're after through the quote form or give us a call. Photos help but aren't required, and we can recommend the right scope if you're not sure."),
        ("What's the difference between a wash, a Full Detail and a coating?", "A wash is recurring maintenance cleaning that keeps salt and grime off. A Full Detail is a deep reset — brightwork, stains, compartments and interior. Wax or a ceramic coating goes on top to add gloss and protection that lasts."),
        ("Wax or ceramic — which do I need?", "It depends on the boat's condition and how long you want the protection to last. Wax is a great refresh on a finish that's already in shape; ceramic lasts far longer but needs corrected gelcoat first. We never coat over oxidation or wax."),
        ("How often should I schedule a wash?", "It comes down to how much the boat is used and whether it's covered or in the open. Weekly, bi-weekly and monthly are all common — we'll recommend a cadence and you set the schedule."),
        ("Do you work on boats over 50 feet?", "Yes. Larger boats and yachts are quoted for the added surface area and time, but they're well within what we handle."),
        ("What happens if it rains?", "We'll reschedule to the next good window — no charge for weather. Recurring plans build this in, so a rained-out visit just shifts."),
        ("How do memberships work?", "Memberships put recurring work on a simple plan at member rates — Silver keeps it clean, Gold keeps it maintained, and Platinum manages the boat for you. Every plan is quoted to your boat. See the membership page for details."),
    ]
    faq_html = "".join(
        f"<details class=\"pw-faqitem\"><summary>{escape(q)}</summary><p>{escape(a)}</p></details>"
        for q, a in faqs
    )
    faq_schema = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in faqs
        ],
    }
    business_schema = {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "@id": f"{canonical_url}#business",
        "name": "Propwash Marine Detailing",
        "url": canonical_url,
        "telephone": "+1-561-291-8554",
        "areaServed": ["Stuart", "Boca Raton", "Fort Lauderdale"],
        "sameAs": ["https://instagram.com/propwashmarine", "https://nextdoor.com/page/propwash-marine-detailing-boca-raton-fl/"],
    }
    breadcrumb_schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "FAQ", "item": canonical_url},
        ],
    }
    return render_tokens(
        (ROOT / "src" / "faq-template.html").read_text(),
        {
            "SHARED_STYLES": shared_styles,
            "FOOTER_AREA": footer_area,
            "FAQ_HTML": faq_html,
            "FAQ_SCHEMA": json.dumps(faq_schema, separators=(",", ":")),
            "BUSINESS_SCHEMA": json.dumps(business_schema, separators=(",", ":")),
            "BREADCRUMB_SCHEMA": json.dumps(breadcrumb_schema, separators=(",", ":")),
        },
    )


city_outputs = []
for slug, data in CITY_DATA.items():
    city_directory = ROOT / f"boat-detailing-{slug}"
    if city_directory.exists():
        shutil.rmtree(city_directory)
    city_directory.mkdir(parents=True)
    city_document = render_city_page(slug, data, styles)
    city_file = city_directory / "index.html"
    city_file.write_text(city_document)
    city_outputs.append(city_directory)

membership_directory = ROOT / "membership"
if membership_directory.exists():
    shutil.rmtree(membership_directory)
membership_directory.mkdir(parents=True)
(membership_directory / "index.html").write_text(render_membership_page(styles))

legal_outputs = []
for slug, page in LEGAL_PAGES.items():
    legal_file = ROOT / f"{slug}.html"
    legal_file.write_text(
        render_legal_page(slug, page, styles, shared_header, shared_mobile_nav, shared_footer)
    )
    legal_outputs.append(legal_file)

services_directory = ROOT / "services"
if services_directory.exists():
    shutil.rmtree(services_directory)
services_directory.mkdir(parents=True)
(services_directory / "index.html").write_text(render_services_page(styles))

gallery_directory = ROOT / "gallery"
if gallery_directory.exists():
    shutil.rmtree(gallery_directory)
gallery_directory.mkdir(parents=True)
(gallery_directory / "index.html").write_text(render_gallery_page(styles))

faq_directory = ROOT / "faq"
if faq_directory.exists():
    shutil.rmtree(faq_directory)
faq_directory.mkdir(parents=True)
(faq_directory / "index.html").write_text(render_faq_page(styles))

sitemap_entries = [
    f"  <url><loc>{BASE_URL}/</loc><changefreq>weekly</changefreq><priority>1.0</priority></url>",
    f"  <url><loc>{BASE_URL}/membership/</loc><changefreq>monthly</changefreq><priority>0.8</priority></url>",
    f"  <url><loc>{BASE_URL}/services/</loc><changefreq>monthly</changefreq><priority>0.9</priority></url>",
    f"  <url><loc>{BASE_URL}/gallery/</loc><changefreq>monthly</changefreq><priority>0.7</priority></url>",
    f"  <url><loc>{BASE_URL}/faq/</loc><changefreq>monthly</changefreq><priority>0.7</priority></url>",
]
sitemap_entries.extend(
    f"  <url><loc>{BASE_URL}/boat-detailing-{slug}/</loc><changefreq>monthly</changefreq><priority>0.8</priority></url>"
    for slug in CITY_DATA
)
sitemap = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "\n".join(sitemap_entries)
    + "\n</urlset>\n"
)
(ROOT / "sitemap.xml").write_text(sitemap)

# Add the Google Analytics tag to every published page.
_ga_pages = [
    ROOT / "index.html",
    ROOT / "thank-you.html",
    ROOT / "privacy.html",
    ROOT / "terms.html",
    ROOT / "refund.html",
    membership_directory / "index.html",
    services_directory / "index.html",
    gallery_directory / "index.html",
    faq_directory / "index.html",
]
_ga_pages += [d / "index.html" for d in city_outputs]
for _p in _ga_pages:
    inject_ga(_p)

# Recent work pages, blog posts, city "Recent work" strips and their sitemap entries.
import build_content
build_content.main()

if DIST.exists():
    shutil.rmtree(DIST)
(DIST / "assets" / "logo").mkdir(parents=True)
(DIST / "assets" / "video").mkdir(parents=True)
shutil.copytree(OUT, DIST / "assets" / "v4")
shutil.copytree(PORTAL_IMAGES, DIST / "assets" / "portal")
shutil.copytree(PORTAL_DEMO_ASSETS, DIST / "assets" / "portal-demo")
for filename in ("brandmark.png", "wordmark.png", "favicon.png", "favicon-32x32.png", "favicon-16x16.png", "apple-touch-icon.png", "favicon.ico"):
    shutil.copy2(ROOT / "assets" / "logo" / filename, DIST / "assets" / "logo" / filename)
for filename in ("hero-v4.mp4",):
    shutil.copy2(ROOT / "assets" / "video" / filename, DIST / "assets" / "video" / filename)
for filename in ("index.html", "thank-you.html", "privacy.html", "terms.html", "refund.html", "robots.txt", "sitemap.xml", "llms.txt", "_redirects", "lead-source.js"):
    shutil.copy2(ROOT / filename, DIST / filename)
for city_directory in city_outputs:
    shutil.copytree(city_directory, DIST / city_directory.name)
shutil.copytree(membership_directory, DIST / membership_directory.name)
shutil.copytree(services_directory, DIST / services_directory.name)
shutil.copytree(gallery_directory, DIST / gallery_directory.name)
shutil.copytree(faq_directory, DIST / faq_directory.name)
for _extra in ("work", "blog", "app", "dockside", "content"):
    if (ROOT / _extra).exists():
        shutil.copytree(ROOT / _extra, DIST / _extra)
if (ROOT / "assets" / "work").exists():
    shutil.copytree(ROOT / "assets" / "work", DIST / "assets" / "work")
shutil.copytree(ROOT / "assets" / "app", DIST / "assets" / "app")
shutil.copytree(ROOT / "assets" / "dockside", DIST / "assets" / "dockside")
print(f"Built {ROOT / 'index.html'} ({len(document.encode()):,} bytes)")
print(f"Built {len(city_outputs)} city landing page(s): {', '.join(path.name for path in city_outputs)}")
print(f"Built the membership landing page at {membership_directory}")
print(f"Built {len(legal_outputs)} legal page(s): {', '.join(path.name for path in legal_outputs)}")
print(f"Created {len(image_sources)} optimized production images and the full hero video")
print(f"Prepared deployable folder at {DIST}")
