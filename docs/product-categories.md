# Product categories

Each product gets one category, and each state's `taxability.csv` says whether
that category is taxed there. This page explains where the category names come
from, how a product's category is found, and how to add a state.

## Where the names come from

Every category name comes from an official source. Nothing is invented. The
source is recorded in each row's `basis` and `ref` columns.

| Basis | Used for | `ref` holds | Example |
|---|---|---|---|
| `sst` | Anything the [Streamlined Sales Tax](https://www.streamlinedsalestax.org/) Library of Definitions defines. This is always tried first. | the SST reference number | `candy`, ref `40010` |
| `stripe` | Things SST does not define, using [Stripe's product tax codes](https://docs.stripe.com/tax/tax-codes) | the Stripe tax code | `software_as_a_service`, ref `txcd_10103000` |
| `state_law` | Things neither SST nor Stripe defines | the statute | `printed_newspapers`, ref `RCW 82.08.0253` |

This mirrors how the big tax engines work. Avalara, TaxJar and Stripe Tax each
keep their own official code list and map every code to each state's rules,
with SST definitions as the base for SST states.

A name that is not in the state's file, such as `groceries`, is refused with an
error. The engine never guesses.

## How a product's category is found

When the engine taxes a Stripe invoice line, it checks these in order:

1. `tax_category` metadata on the invoice line.
2. `tax_category` metadata on the invoice item the line came from.
3. `tax_category` metadata on the product.
4. The product's Stripe tax code, turned into a category by
   `adapters/stripe_tax_codes.py`. For example, `txcd_30011000` (Clothing)
   becomes `clothing`.
5. Otherwise the product is `general`, and it is taxed.

Step 5 matches the other engines. An item with no category is taxed as general
goods, because tax charged by mistake can be refunded, but tax that was not
charged becomes the business's debt. A Stripe tax code that isn't in the list
is also treated as `general`.

To set a category in the Stripe Dashboard, open the product, go to Metadata,
and add the key `tax_category` with a category name from the table below.
Alternatively, give the product a Stripe tax code that is in the list.

## Rules by state

From each state's `taxengine/states/<state>/taxability.csv`. "Local tax only" and
"food rate only" are the `reduced` rule: the rate file's food rate. Georgia, Arkansas, Kansas and Oklahoma
exempt groceries from their state tax but not from county and city taxes; North Carolina
taxes them at a flat 2% instead of 6.75% to 8.25%, Utah at 3%, Tennessee at a 4%
state rate plus local tax, and Missouri at a 1.225% state rate plus local tax. "Above $250 an item" is the `above 250` rule: only the part of
each item's price over $250 is taxed (clothing in Rhode Island; a $275 suit is taxed on $25).
A percentage such as "7.35%" is the `at 7.35%` rule: the category has a state rate of its
own, used in place of the general one (meals in Connecticut). It is only for states with no
local taxes; anywhere else the engine refuses it. "7.75% on the whole price over
$1,000 an item" is the `at 7.75% over 1000` rule: an item priced over $1,000 is taxed at
7.75% on its whole price, and one at or under $1,000 at the general rate (luxury goods in
Connecticut). "Plus 0.75% in towns with a meals excise" is the `meals` rule: the state
rate plus the town's local meals tax (Massachusetts; see its README). In Pennsylvania every
taxed category also pays Allegheny County's 1% or Philadelphia's 2% when delivered there
(see its README). Virginia's "1%" is the `reduced` rule too: groceries pay 1% everywhere, with no
state or regional tax. So is South Carolina's "county food rate": unprepared food pays no
state tax, and 0% to 2% by county. Illinois has three rates at every address: the general
one, a "grocery rate" (the `reduced` rule: no state tax since 2026, only local grocery and
transit taxes) and a "drug rate" (the `drugs` rule: 1% state plus local taxes on drugs and
medical appliances). Its shipping "as most of the goods" is the `majority` rule: exempt when
exempt goods cost more than taxed ones, else taxed in full at the rate of the goods that
cost the most (see its README). New York's "under $110 an item: local clothing rate only" is
the `reduced under 110` rule: an item priced under $110 pays the place's clothing rate (no
state tax, and no local tax in New York City and ten counties), one at $110 or more the
full rate. Its shipping "in full with any taxed goods" is the `with taxed goods` rule.
"On 80% of the price" is the `on 80%` rule: the full rate on that share of the price (news
delivered electronically in Texas, an information service with 20% exempt). Alaska's "by place" is
the `by place` rule: each member city and borough of the Alaska Remote Seller Sales Tax
Commission taxes the category unless its own code exempts it (prescription drugs in most,
groceries in Juneau), so the rate depends on where the address is (see its README).

| Category | Basis | Ref | Taxed in WA? | Taxed in OH? | Taxed in GA? | Taxed in NC? | Taxed in IN? | Taxed in MI? | Taxed in NJ? | Taxed in WI? | Taxed in MN? | Taxed in UT? | Taxed in AR? | Taxed in TN? | Taxed in RI? | Taxed in KY? | Taxed in NV? | Taxed in WY? | Taxed in WV? | Taxed in VT? | Taxed in ND? | Taxed in SD? | Taxed in KS? | Taxed in OK? | Taxed in NE? | Taxed in IA? | Taxed in CT? | Taxed in ME? | Taxed in MD? | Taxed in MA? | Taxed in DC? | Taxed in PA? | Taxed in VA? | Taxed in SC? | Taxed in FL? | Taxed in MO? | Taxed in MS? | Taxed in IL? | Taxed in NY? | Taxed in TX? | Taxed in CA? | Taxed in AL? | Taxed in AZ? | Taxed in ID? | Taxed in HI? | Taxed in NM? | Taxed in AK? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `general` | stripe | txcd_99999999 | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | by place |
| `clothing` | sst | 20010 | yes | yes | yes | yes | yes | yes | no | yes | no | yes | yes | yes | above $250 an item | yes | yes | yes | yes | no | yes | yes | yes | yes | yes | yes | 7.75% on the whole price over $1,000 an item | yes | yes | above 175 | yes | no | yes | yes | yes | yes | yes | yes | under $110 an item: local clothing rate only | yes | yes | yes | yes | yes | yes | yes | by place |
| `clothing_accessories` | sst | 20020 | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | 7.75% on the whole price over $1,000 an item | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | by place |
| `jewelry` | stripe | txcd_30060007 | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | 7.75% on the whole price over $5,000 an item | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | by place |
| `food_and_food_ingredients` | sst | 40030 | no | no | local tax only | food rate only | no | no | no | no | no | food rate only | food rate only | food rate only | no | no | no | no | no | no | no | yes | local tax only | local tax only | no | no | no | no | no | no | no | no | 1% | county food rate | no | food rate only | 5% | grocery rate | no | no | no | yes | city food rate only | yes | yes | yes | by place |
| `candy` | sst | 40010 | no | no | local tax only | yes | yes | no | yes | yes | yes | food rate only | yes | yes | yes | yes | no | no | no | no | yes | yes | local tax only | local tax only | no | yes | yes | yes | yes | no | no | no | 1% | county food rate | yes | food rate only | 5% | yes | yes | yes | no | yes | city food rate only | yes | yes | yes | by place |
| `prepared_food` | sst | 41000 | yes | no, if sold to take away | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | no (separate 9% meals tax) | yes | yes | yes | yes | yes | yes | 7.35% | 8% | yes | 6.25%, plus 0.75% in towns with a meals excise | 10% | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | by place |
| `soft_drinks` | sst | 40050 | yes | yes | local tax only | yes | yes | no | yes | yes | yes | food rate only | yes | food rate only | yes | yes | no | no | yes | yes | yes | yes | local tax only | local tax only | no | yes | yes | yes | yes | no | 8% | yes | 1% | county food rate | yes | food rate only | 5% | yes | yes | yes | yes | yes | city food rate only | yes | yes | yes | by place |
| `bottled_water` | sst | 40060 | yes | no, unless sweetened | local tax only, unless sweetened | food rate only | no | no | no | no | no | food rate only | food rate only | food rate only | no | no | no | no | no | no | no | yes | local tax only | local tax only | no | no | no | yes | no | no | no | no | 1% | county food rate | no | food rate only | 5% | grocery rate | yes | no | no | yes | city food rate only | yes | yes | yes | by place |
| `dietary_supplements` | sst | 40020 | yes | yes | yes | yes | yes | no | no | yes | yes | yes | yes | yes | yes | yes | yes | no | no | no | yes | yes | local tax only | yes | yes | yes | no | yes | no | yes | no | no | yes | yes | no | yes | yes | grocery rate | no | no | yes | yes | yes | yes | yes | yes | by place |
| `prescription_drugs` | sst | 51020 | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | drug rate | no | no | no | no | no | no | no | no | by place |
| `over_the_counter_drugs` | sst | 51130 | yes | yes | yes | yes | yes | yes | no | yes | no | yes | yes | yes | yes | yes | yes | yes | yes | no | yes | yes | yes | yes | yes | yes | no | yes | no | yes | no | no | no | yes | no | yes | yes | drug rate | no | no | yes | yes | yes | yes | yes | yes | by place |
| `digital_products` | sst | 31000 | yes | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) | no rule (refused) |
| `digital_audio_visual_works` | sst | 31040 | yes | yes | yes, if bought to keep | yes | yes | no | yes | yes | yes | yes | yes | yes | yes | no | no | yes, if bought to keep | no | yes | no | yes | no | no | yes | yes | yes | yes | yes | no | yes | yes | no | no | no | no | yes | no | no | yes | no | yes | yes | yes | yes | yes | by place |
| `digital_audio_works` | sst | 31070 | yes | yes | yes, if bought to keep | yes | yes | no | yes | yes | yes | yes | yes | yes | yes | yes | no | yes, if bought to keep | no | yes | no | yes | no | no | yes | yes | yes | yes | yes | no | yes | yes | no | no | no | no | yes | no | no | yes | no | yes | yes | yes | yes | yes | by place |
| `digital_books` | sst | 31100 | yes | yes | yes, if bought to keep | yes | yes | no | yes | yes | yes | yes | yes | yes | yes | yes | no | yes, if bought to keep | no | yes | no | yes | no | no | yes | yes | yes | yes | yes | no | yes | yes | no | no | no | no | yes | no | no | yes | no | yes | yes | yes | yes | yes | by place |
| `prewritten_software` | sst | 30040 | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | yes | by place |
| `prewritten_software_electronic` | sst | 30050 | yes | yes | no | yes | yes | yes | yes | yes | yes | yes | no | yes | yes | yes | no | yes | yes | yes | yes | yes | yes | no | yes | yes | yes | yes | yes | yes | yes | yes | no | no | no | no | yes | yes | yes | yes | no | yes | yes | no | yes | yes | by place |
| `nontaxable` | stripe | txcd_00000000 | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no | no |
| `software_as_a_service` | stripe | txcd_10103000 | yes | yes (treated as business use) | no | no | no | no | no | no | no | yes | no | yes | yes | yes | no | no | yes | yes | no | yes | no | no | no | yes | yes | no | yes | yes | yes | yes | no | yes | no | no | no | no | yes | no | no | no | yes | no | yes | yes | by place |
| `software_as_a_service_business` | stripe | txcd_10103001 | yes | yes | no | no | no | no | no | no | no | yes | no | yes | yes | yes | no | no | yes | yes | no | yes | no | no | no | no | 1% | no | 3% | yes | yes | yes | no | yes | no | no | no | no | yes | no | no | no | yes | no | yes | yes | by place |
| `software_as_a_service_personal` | stripe | txcd_10103000 | yes | no | no | no | no | no | no | no | no | yes | no | yes | yes | yes | no | no | yes | yes | no | yes | no | no | no | yes | yes | no | yes | yes | yes | yes | no | yes | no | no | no | no | yes | no | no | no | yes | no | yes | yes | by place |
| `digital_newspapers` | stripe | txcd_10304000 | no, if it is the electronic edition of a printed paper | no | yes, if bought to keep | yes, subscriptions too | no | no | no | no | no | no | no | no | no | yes | no | no | no | no | no | yes | no | no | no | yes | no | yes | yes | no | yes | no | no | yes | no | no | no | no | no | on 80% of the price | no | yes | yes | no | yes | no | by place |
| `printed_newspapers` | state_law | RCW 82.08.0253 (OH: R.C. 5739.02(B)(4); GA: Rule 560-12-2-.77; NC: S.L. 2013-316; IN: IC 6-2.5-5-17; MI: MCL 205.54a; NJ: N.J.S.A. 54:32B-8.7; WI: Wis. Stat. 77.54(15); MN: Minn. Stat. 297A.68 subd. 10; UT: Utah Code 59-12-104; AR: Rule GR-48; TN: Tenn. Code 67-6-329; RI: R.I. Gen. Laws 44-18-30(2); KY: 103 KAR 27:140; NV: NRS 372.315; WY: W.S. 39-15-105(a)(viii)(D); WV: W. Va. Code 11-15-9(a)(10); VT: 32 V.S.A. 9741(15); ND: NDCC 57-39.2-04; SD: SDCL 10-45-2; KS: K.A.R. 92-19-12; OK: OAC 710:65-13-190; NE: Reg-1-054; IA: Iowa Code 423.3(55); CT: Conn. Gen. Stat. 12-412(114); ME: 36 M.R.S. 1811; MD: COMAR 03.06.01.04; MA: G.L. c. 64H s. 6(m); DC: D.C. Code 47-2001(n)(1)(O); PA: REV-717; VA: Va. Code 58.1-609.6(3); SC: S.C. Code 12-36-2120(8); FL: Fla. Admin. Code 12A-1.008(1)(b)2; MO: 12 CSR 10-110.400(1); MS: Miss. Code 27-65-111(b); IL: 86 Ill. Adm. Code 130.2105; NY: Tax Law 1115(a)(5); TX: Tax Code 151.319; CA: Regulation 1590; AL: Rule 810-6-1-.110; AZ: A.R.S. 42-5066; ID: Idaho Code 63-3612; HI: HRS 237-13; NM: NMSA 7-9-64; AK: AS 29.45.650, as each member's code exempts) | no | no | yes | yes | no | no | no | no | no | no | no | no | no | yes | no | no | yes, unless delivered by a route carrier | no | no | yes | yes | no | no | no | no | yes | yes | no | yes | no | no | no | no | yes | no | no | no | no | yes | no | yes | yes | yes | no | by place |
| `delivery_charges` | sst | 11010 | in the same share as the taxed goods | in the same share as the taxed goods | in the same share as the taxed goods | in the same share as the taxed goods | in the same share as the taxed goods | no | in the same share as the taxed goods | in the same share as the taxed goods | in the same share as the taxed goods | no | in the same share as the taxed goods | in the same share as the taxed goods | in the same share as the taxed goods | in the same share as the taxed goods | no | no | in the same share as the taxed goods | in the same share as the taxed goods | in the same share as the taxed goods | in the same share as the taxed goods | no | no | in the same share as the taxed goods | no | in the same share as the taxed goods | no, if listed separately | no, if listed separately | no, if listed separately | yes, when charged separately | in the same share as the taxed goods | no | in the same share as the taxed goods | in the same share as the taxed goods | in the same share as the taxed goods | in the same share as the taxed goods | as most of the goods | in full with any taxed goods | in the same share as the taxed goods | no (by carrier, stated separately) | no (by carrier, billed separately) | no (stated separately) | no (stated separately) | yes | yes | in the same share as the taxed goods |

Each row also has a description and a link to its official source.

States with no file yet tax `general` and `delivery_charges`, and exempt
`nontaxable`. Any other category is an error there.

## Stripe tax codes the engine understands

| Stripe tax code | Category |
|---|---|
| txcd_99999999 General - Tangible Goods | `general` |
| txcd_00000000 Nontaxable | `nontaxable` |
| txcd_30011000 Clothing and Footwear | `clothing` |
| txcd_30060001 Purses and Handbags, txcd_30060015 Luggage, txcd_30060013 Umbrellas, txcd_30060101 Wallets, txcd_30060016 Watches, txcd_30060018 Watches - Smart | `clothing_accessories` |
| txcd_30060007 Jewelry | `jewelry` |
| txcd_32020001 Prescription Drugs | `prescription_drugs` |
| txcd_32020002 Drugs - Over the Counter | `over_the_counter_drugs` |
| txcd_10302000 Digital Books | `digital_books` |
| txcd_10401100 Digital Audio Works | `digital_audio_works` |
| txcd_10402100 Digital Audio Visual Works | `digital_audio_visual_works` |
| txcd_10202000, txcd_10202003 Downloadable Software | `prewritten_software_electronic` |
| txcd_10103000, txcd_10103100 SaaS - personal use | `software_as_a_service_personal` |
| txcd_10103001, txcd_10103101 SaaS - business use | `software_as_a_service_business` |
| txcd_10304000 to txcd_10304102 Digital Newspapers | `digital_newspapers` |

| txcd_40040000 Food, txcd_40040004 Baby food, txcd_40070005 Snack foods, txcd_40090005 Infant formula, txcd_40100002 Candy (contains flour), txcd_41050006 Coffee, txcd_41050008 Tea leaves | `food_and_food_ingredients` |
| txcd_40060003 Prepared foods | `prepared_food` |
| txcd_40100001 Candy and sweets | `candy` |
| txcd_40090001 Dietary supplements | `dietary_supplements` |
| txcd_41030001, txcd_41030002 Bottled water (plain or carbonated, unsweetened) | `bottled_water` |
| txcd_41040002, txcd_41040003, txcd_41040005, txcd_41040008 Soft drinks and sweetened tea or water | `soft_drinks` |

Codes whose meaning is unclear (nutritional supplements, flavored water, food
bundles) and delivery codes are not in the list: give those products
`tax_category` metadata.

## Adding a state

1. Make a folder `taxengine/states/<state>/` with a `taxability.csv` that has
   the same columns.
2. For an SST state, fill in the `sst` rows from that state's SST taxability
   matrix. The matrix is free and public, on the SST website and usually as a
   PDF on the state's tax department site. It gives taxable or exempt for each
   SST reference number. Use the official SST number as `ref`.
3. For a non-SST state, use the same category names, and take each answer from
   the state's own tax department rules.
4. Add `stripe` and `state_law` rows for what that state treats specially.
5. Cite the official source in every row. Each state's rules should be checked
   by a tax adviser before going live.
6. Give the folder an `__init__.py` with `STATE`, `NAME` and `TAXABILITY_FILE`
   (see `taxengine/states/washington/__init__.py`), and add it to `STATES` in
   `taxengine/states/__init__.py`. `tests/test_states.py` checks every state's
   file has `general`, `nontaxable`, `delivery_charges` and a rule for every
   mapped Stripe tax code.
