**Project Initial Details**

AI-HDB Resale Price Advisor

**Module:** INF1103    **Team:** Team 8    **Members:** Ethan, Jiu Chuan, Ilysia, Marcus, Jun Feng

**Repository:** https://github.com/Floop-byte/INF1103Group8Project

# **1\. Problem Statement and Target Users**

## **The problem**

A buyer starting an HDB resale search has requirements in mind: a town, a size, a floor, a lease long enough for their plans, a price they can afford and no way to tell whether they can be met at once by themselves.

Individual prices are hard to read because flats vary so widely. Among four-room resale transactions in Punggol over the last twelve months, price per square metre ranged from roughly $6,914 at the 25th percentile to $7,829 at the 75th. A buyer cannot tell whether a $60,000 gap reflects a better unit or an optimistic seller.

The harder problem is that requirements interact. A long lease, a high storey, a mature town and a low price rarely coexist, and a buyer holding all four will search for months without learning which one is the obstacle. Property portals (e.g PropertyGuru) answer only the question asked. Listings that match, or nothing at all. They do not state which requirement is doing the damage, or what the buyer would have to give up.

**Our approach**

The buyer describes what they are looking for in their own words. The system computes where the asking price sits against comparable recent transactions, then uses AI to weigh that position and the flat’s attributes against their description, returning pros, cons and a confidence level.

The system does not recommend a purchase, instead, the output provides an estimated price for the buyer’s query in the current HDB market.

## **Target users**

HDB resale buyers forming price and feature expectations before or during a search, particularly first-time buyers with no reference point for what their budget allows.

# **2\. User Inputs**

Single free-text field, collected through the terminal by the I/O Manager.

| Input | Type | Validation |
| :---- | :---- | :---- |
| Buyer query | Free text | Minimum 40 characters; describes town, flat type, floor range floor area per square metre, remaining lease and price |

The buyer query field is deliberately unstructured. The input text field will have a placeholder text that states the format and information that is recommended to the user for inputting, such as “town, flat type, storey range, floor area (in sqm), remaining lease, resale price”.  
For example, buyers will be able to input something like, "I want a house in Ang Mo Kio that is at least 3 rooms, and is 8 stories high, it should be at least 60 sqm, and have a remaining lease of 50 years minimum. Resale price should range around 260k-350k "

# **3\. Use of AI**

## **How AI is used**

The AI API is the core engine. The text input of the buyer’s description of what they want is semi-structured so buyers can add additional, less common requirements. However, buyers are given a structure of what information they should provide to get better results.

**AI Workflow**  
The AI API is the core engine. The buyer’s sentence is the only input, and turning an open-ended description of requirements into a search, then judges what the results mean. Once the API call is removed, there will be nothing to search with.

\- AI calls a function that computes the records (using data manager functions) to comparable units (same town, same flat type, similar floor area, last twelve months) and computes the median, 25th and 75th percentile price per square metre   
\- Compare data with the buyer’s budget and description and have the AI return an advisory assessment rather than a recommendation

**Output**

| Field | Description |
| :---- | :---- |
| criteria | Buyer’s search description |
| price\_range  | What matching flats actually sold for, as a range and a median |
| preference\_match | 0–10, how closely the listing matches the described wants |
| constraints | States which description is holding back search results |
| confidence | Rating of 0-1.0 of how confident AI is and combine the model's rating with a measure of our code computed from the number of comparables found and how much the buyer actually specified, and take the lower.  |
| pros | Points in the flat’s favour, each tied to an attribute or comparable |
| cons | Specific drawbacks or trade-offs, stated plainly |
| reasoning | Short paragraph on how pros and cons were weighed |

# **4\. Business Rules**

Applied by the Logic Manager. Thresholds are derived from the comparable set at runtime rather than hardcoded, so they adapt to each town and flat type. Outcomes are advisory labels and flags, never a purchase instruction.

**Rule 1 – Unrealistic Budget**  
If fewer than five transactions match the buyer's criteria, AND the AI identifies price as the binding constraint, AND the AI's confidence is 0.70 or higher, then label the result as "budget unrealistic" and report the shortfall and how far the stated price would need to move before options appear.  
**Rule 2 – No Matches**  
 If the search returns no transactions at all, do not report an empty result. Report which requirement is blocking the search and which description criteria need to be changed to provide better results.  
**Rule 3 – Thin Evidence**  
 If fewer than five transactions match, label the result as "insufficient data" and suppress the price range.  
**Rule 4 – Low Confidence**  
 If the confidence value falls below 0.50, or the AI call failed to complete, label the result as "low confidence" and replace the assessment with stated caveats naming the cause. The system will state whether the query was too vague or too few transactions were found.  
**Rule 5 – High Confidence**  
 If at least twenty transactions match, AND confidence is 0.70 or higher, label the criteria as "achievable" and report the full price range and typical profile. This is the outcome the buyer is hoping for.  
**Rule 6 – Default**  
 If none of the above conditions apply, label the result as "tight but viable":  matches exist, but the set is small enough that the buyer should expect limited choice.

## **Data source**

Official HDB resale records from [data.gov.sg](http://data.gov.sg) under the Open Data Licence, bundled in the repository so the application runs without network access. The primary file covers January 2017 onwards, 240,345 transactions across 26 towns, 25,472 of them in the last twelve months. It is used for comparison because it includes the remaining\_lease field. HDB notes  resale prices are indicative only, since agreed prices depend on many factors, the assessment is a reference point, not a valuation or financial advice.

# **5\. Repository Information**

**Repository:** https://github.com/Floop-byte/INF1103Group8Project