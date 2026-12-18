import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:lab10_from_lab9/fullstack/api_client.dart';
import 'package:lab10_from_lab9/fullstack/shop_cubit.dart';
import 'package:lab10_from_lab9/fullstack/shop_ui.dart';
import 'package:lab10_from_lab9/providers/local_store.dart';
import 'package:lab10_from_lab9/providers/notes_vault_provider.dart';
import 'package:lab10_from_lab9/providers/theme_cubit.dart';
import 'package:lab10_from_lab9/screens/notes_vault_screen.dart';

const product = {
  'id': 1, 'name': 'Air Max', 'brand': 'Nike', 'category': 'Running',
  'description': 'Demo sneakers', 'price_cents': 7499000,
  'sale_price_cents': 6749100, 'discount': 10, 'sizes': {'40': 3, '41': 0},
  'image_url': 'https://example.test/shoe.jpg', 'total_units': 3,
};

Future<ShopCubit> openApp(WidgetTester tester, String role, {bool Function()? offline}) async {
  tester.view.devicePixelRatio = 1;
  tester.view.physicalSize = const Size(320, 640);
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  SharedPreferences.setMockInitialValues({});
  final store = LocalStore(await SharedPreferences.getInstance());
  final vault = await NotesVaultProvider.load();
  final api = ApiClient(client: MockClient((request) async {
    final path = request.url.path;
    if (path == '/products' && offline?.call() == true) {
      throw http.ClientException('Offline');
    }
    if (path == '/stores') return http.Response('{}', 503);
    final Object body = switch (path) {
      '/products' || '/stores/1/products' => [product],
      '/me' => {'role': role, 'email': 'long.name@example.test'},
      '/favorites' => [1],
      '/admin/stats' => {'orders': 4},
      '/orders' => [
        {
          'id': 9, 'status': 'preparing', 'items': [],
          'total_cents': 6749100, 'address': 'Almaty', 'fulfillment': 'pickup',
        },
      ],
      '/stores/1' => {
        'name': 'Demo store', 'description': 'Almaty', 'photos': [],
        'address_hint': 'Almaty', 'district': 'Almaly', 'hours': '10–20',
        'available_models': 1,
      },
      '/delivery/estimate' => {'fee_cents': 100000, 'eta_min_days': 1, 'eta_max_days': 2},
      _ => [],
    };
    return http.Response(jsonEncode(body), 200);
  }));
  if (role != 'guest') api.token = 'test-session';
  final shop = ShopCubit(api, store);
  await shop.initialize();
  expect(shop.state.catalogError, isNull);
  await tester.pumpWidget(
    ChangeNotifierProvider(create: (_) => vault,
      child: MultiBlocProvider(providers: [
        BlocProvider(create: (_) => shop),
        BlocProvider(create: (_) => ThemeCubit(store)),
      ], child: const SneakerHubFullstackApp()),
    ),
  );
  await tester.pumpAndSettle();
  return shop;
}

void main() {
  testWidgets('Retry stays visible after scrolling and restores the bag', (tester) async {
    var offline = false;
    var requests = 0;
    final shop = await openApp(tester, 'customer', offline: () {
      requests++;
      return offline;
    });
    shop.addToCart(1, 40, storeId: 1);
    await tester.pumpAndSettle();
    await tester.drag(find.byType(CustomScrollView).first, const Offset(0, -420));
    await tester.pumpAndSettle();
    offline = true;
    await tester.tap(find.byTooltip('Refresh products and orders'));
    await tester.pumpAndSettle();
    final retry = find.byKey(const ValueKey('offline-retry'));
    expect(retry.hitTestable(), findsOneWidget);
    expect(shop.state.products, isNotEmpty);
    shop.selectTab(3);
    await tester.pumpAndSettle();
    expect(find.byType(CartPage), findsOneWidget);
    await tester.tap(retry);
    await tester.pumpAndSettle();
    expect(find.text('Offline mode'), findsOneWidget);
    final before = requests;
    offline = false;
    await tester.tap(retry);
    await tester.pumpAndSettle();
    expect(requests, before + 1);
    expect(retry, findsNothing);
    expect(shop.state.catalogError, isNull);
    expect(shop.state.cart.single.quantity, 1);
    expect(shop.state.user, isNotNull);
    await tester.pumpWidget(const SizedBox.shrink());
  });

  for (final create in [false, true]) {
    testWidgets('Recovery screen at 320 x 640, create: $create', (tester) async {
      await openApp(tester, create ? 'customer' : 'guest');
      final navigator = tester.state<NavigatorState>(find.byType(Navigator));
      navigator.push(MaterialPageRoute<String>(builder: (_) => RecoveryPage(create: create)));
      await tester.pumpAndSettle();
      final button = find.text(create ? 'Create recovery code' : 'Save new password');
      expect(button, findsOneWidget);
      if (!create) {
        await tester.ensureVisible(button);
        await tester.tap(button);
        await tester.pumpAndSettle();
        expect(find.text('Enter your email and recovery code.'), findsOneWidget);
      }
      navigator.pop();
      await tester.pumpAndSettle();
    });
  }
  testWidgets('Cloud sign-in and registration fit a small phone', (tester) async {
    await openApp(tester, 'guest');
    expect(find.text('Store admin'), findsNothing);
    final register = find.text('New here? Create an account');
    await tester.ensureVisible(register);
    await tester.tap(register);
    await tester.pumpAndSettle();
    expect(find.text('Create my account'), findsOneWidget);
  });

  for (final role in ['customer', 'courier', 'admin']) {
    testWidgets('All $role tabs at 320 x 640', (tester) async {
      final shop = await openApp(tester, role);
      final tabs = switch (role) {
        'customer' => [CatalogPage, FavoritesPage, StoresPage, CartPage, OrdersPage, ProfilePage],
        'admin' => [InventoryPage, OrdersPage, StatsPage, ProfilePage],
        _ => [OrdersPage, ProfilePage],
      };
      for (var index = 0; index < tabs.length; index++) {
        shop.selectTab(index);
        await tester.pumpAndSettle();
        expect(find.byType(tabs[index]), findsOneWidget);
        expect(tester.takeException(), isNull);
      }
      final navigator = tester.state<NavigatorState>(find.byType(Navigator));
      if (role == 'customer') {
        for (final screen in const [
          ProductPage(productId: 1), StoreDetailPage(storeId: 1),
          TransferRequestsPage(), NotesVaultScreen(),
        ]) {
          navigator.push(MaterialPageRoute<void>(builder: (_) => screen));
          await tester.pumpAndSettle();
          expect(find.byType(screen.runtimeType), findsOneWidget);
          navigator.pop();
          await tester.pumpAndSettle();
        }
        shop.addToCart(1, 40, storeId: 1);
        shop.selectTab(3);
        await tester.pumpAndSettle();
        await tester.tap(find.byTooltip('Add one'));
        await tester.pumpAndSettle();
        expect(shop.state.cart.single.quantity, 2);
        final checkout = find.text('Continue to checkout');
        await tester.scrollUntilVisible(
          checkout,
          180,
          scrollable: find.descendant(
            of: find.byType(CartPage),
            matching: find.byType(Scrollable),
          ).first,
        );
        await tester.pumpAndSettle();
        await tester.tap(checkout);
        await tester.pumpAndSettle();
        expect(find.text('Place demo order'), findsOneWidget);
        final address = find.byKey(const ValueKey('delivery'));
        final field = find.descendant(of: address, matching: find.byType(EditableText));
        expect(tester.widget<EditableText>(field).controller.text, isEmpty);
        await tester.enterText(address, 'Abay 12, apt 4');
        await tester.pumpAndSettle();
        expect(tester.widget<EditableText>(field).controller.text, 'Abay 12, apt 4');
      }
      await tester.pumpWidget(const SizedBox.shrink());
    });
  }
}
