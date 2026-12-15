# Customer Analytics & Segmentation: shop keeper + customer portals

## Run
```
pip install -r requirements.txt
python seed_demo.py        # optional: demo products, sales, discounts and logins
streamlit run app.py
```
Demo logins after seeding: keeper / Keeper@123 and CUST-001 … CUST-005 / Customer@123

Your existing users.db keeps working. Existing accounts become shop keepers and their passwords are
upgraded to salted hashes the next time they sign in. Create more keepers with:
`python auth.py create-keeper <username> <password>`

## Look and feel
Light lavender theme matching the new design. The base colours live in `.streamlit/config.toml`; the rest of the styling is in `ui.py` (global theme, login) and `views.py` (banners, KPI cards, illustrations).
The Dashboard page has a month picker in the greeting banner, KPI cards with change vs last month, a spending trend with 6M / 1Y / All, a segment donut, top 5 customers, key insights and quick actions.

## Orders and product photos
- Shop keeper: Shop Manager > Products to add a photo to each product. Customers see it on the product card.
- A customer taps **Buy now**, picks quantity, home delivery or shop pickup, and sends the order (they pay on delivery or pickup).
- The keeper is notified: a pop-up, a banner on the Dashboard, a red badge on Shop Manager and an Orders tab.
- In Orders the keeper confirms the order, sets the delivery date and method (own delivery, courier, local rider, pickup) and a message.
- The customer follows it under **My orders**. A delivered order becomes a normal sale in every report. A cancelled one puts the stock back.
- Your existing database is upgraded automatically the first time you run the app.

## Who sees what
| | Shop keeper | Customer |
|---|---|---|
| Add products, discounts, sales | yes (Shop Manager) | no |
| Excel export of entries and analysis | yes | no |
| Segments, RFM, churn, discount analysis | yes | no |
| Own purchases, recommendations, offers | n/a | yes, own data only |
| Product photos, order handling, delivery dates | yes (Shop Manager > Orders) | no |
| Browse with photos, buy, follow own orders | n/a | yes |

## Files
- app.py: routes by role
- auth.py: accounts, roles, password hashing
- shop.py: products, discounts, purchases, analysis, recommendations, Excel
- keeper_pages.py: Shop Manager and Discount Analysis
- customer.py: customer portal
- dashboard.py, analytics.py, churn.py, insights.py, mapping.py, views.py, ui.py: your existing analytics, updated
