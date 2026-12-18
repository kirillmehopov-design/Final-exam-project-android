# SneakerHub

Flutter mobile application for a fictional sneaker store in Almaty. The project uses Flutter, Cubit, FastAPI and PostgreSQL (SQLite for local development).

## Features

- Catalog of sneakers with search, filters, discounts and sizes.
- Product details with swipeable images.
- Ten fictional stores on a map, branch stock and restock alerts.
- Shared cart and favorites, simulated pickup and delivery.
- Customer, administrator and courier roles, order status and delivery code.
- Dark theme, cached catalog, cart, favorites and offline notes.
- Encrypted session storage, deep links, debounced search and custom app icon and splash.

All stores, stock and deliveries are demonstration data. No real payments, courier tracking or background push notifications.

## Run the app

The default REST endpoint is https://sneakerhub-final-api.onrender.com. The free server can take time to start after inactivity.

1. Download the Android APK from the latest successful run of [GitHub Actions](https://github.com/kirillmehopov-design/Final-exam-project-android/actions).
2. Extract the APK from the artifact ZIP and install it on Android.
3. Register a new customer account. Cloud administrator and courier demo accounts require a separately configured private password; the local demo password does not work on the public server.

To run the source code:

```powershell
flutter create --platforms=android,web .
flutter pub get
python tooling/create_brand_icon.py
dart run flutter_launcher_icons
dart run flutter_native_splash:create
flutter devices
flutter run
```

Select an Android emulator or connected phone for the exam. Chrome can be used during development.

## Local backend (optional)

```powershell
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

From the project root, run Flutter with the Android emulator address:

```powershell
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

For Chrome use http://127.0.0.1:8000. Local demo accounts: customer@demo.test, admin@demo.test and courier@demo.test; local password DemoPass123!. Do not use this password on a public server.

## Code structure

| File / folder | Purpose |
|---|---|
| lib/main.dart | Loads preferences and session before app startup |
| lib/models/ | Product and cart models |
| lib/providers/ | Local storage, theme and secure session |
| lib/fullstack/shop_cubit.dart | Shared application state and actions |
| lib/fullstack/api_client.dart | HTTP requests and error handling |
| lib/fullstack/screens/ | Application screens and navigation |
| lib/fullstack/widgets/ | Reusable UI |
| backend/app.py | FastAPI routes and database access |
| test/ and backend/tests/ | Automated tests |

Main Flutter dependencies: flutter_bloc, provider, http, shared_preferences, flutter_secure_storage, flutter_map, latlong2 and url_launcher. See pubspec.yaml for versions.

## API

- [Health](https://sneakerhub-final-api.onrender.com/health)
- [Products](https://sneakerhub-final-api.onrender.com/products)
- [API documentation](https://sneakerhub-final-api.onrender.com/docs)

Set DATABASE_URL on the API server to a PostgreSQL connection string with TLS. Without it, SQLite uses the local filesystem, which is temporary on free Render services. Starting with an empty database seeds products and stores only in cloud mode without demo credentials. Existing SQLite users and orders are not copied. Local theme and cart data are stored on the device. This is an educational prototype.

## Variant 0 demonstration

1. Open the catalog, product details and cart. Add a product and show the updated badge.
2. Search for a brand and swipe product images.
3. Change the theme, add an item, force-stop and reopen the app. Check saved data.
4. Disable network access, refresh the catalog, then reconnect and tap Retry.
5. Open the relevant source files in the IDE and explain Cubit, context.read/watch, JSON parsing and persistence.

Bonus features: secure token storage, narxoz://store/product/1 deep link, search debounce, custom icon and splash.

## Tests

```powershell
flutter analyze --no-fatal-infos
flutter test
python -m pytest backend/tests -q
```

GitHub Actions builds Android APK and Web and runs Flutter and backend tests. Automated checks do not replace the live Android demonstration.

## Screenshots

Android emulator captures from the previous UI revision. The current build uses shorter product and store titles.

| Catalog | Product | Saved | Store map | Store details |
|---|---|---|---|---|
| ![Catalog](docs/screens/catalog.png) | ![ASICS](docs/screens/asics.webp) | ![Wishlist](docs/screens/saved.png) | ![Map](docs/screens/map.webp) | ![Branch](docs/screens/store.webp) |

| Stock | More sizes | Size selection | Shopping bag | Dark mode |
|---|---|---|---|---|
| ![Stock](docs/screens/stock.webp) | ![Inventory](docs/screens/stock-more.png) | ![Nike](docs/screens/nike.webp) | ![Bag](docs/screens/bag.webp) | ![Dark bag](docs/screens/dark.webp) |


## Email verification and password reset

The API uses Resend over HTTPS. Store RESEND_API_KEY and MAIL_FROM in Render only.
Set SNEAKERHUB_EMAIL_CODES=true after verifying the sender and installing the
updated client. Leave it unset for the original demo registration flow.
With verification enabled, older clients can sign in but cannot create accounts.
A verified domain is required for delivery to arbitrary recipients.
For an existing restricted PostgreSQL deployment, create the email_codes table
from backend/app.py with the database owner and grant the API role read/write access.

Use Forgot password after entering the account email. A code is single-use,
expires after five minutes and allows five attempts. Resend is available after
one minute. A password reset invalidates existing tokens.
The CI PostgreSQL check mocks email delivery and never contacts real mailboxes.
