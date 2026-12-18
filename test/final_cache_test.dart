import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:lab10_from_lab9/providers/local_store.dart';
import 'package:lab10_from_lab9/models/cart_line.dart';

void main() {
  test('Restore saved shopping data and theme', () async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final store = LocalStore(prefs);
    await store.saveDarkMode(true);
    await store.saveCatalog([
      {
        'id': 1, 'name': 'Sneaker', 'brand': 'Test', 'price': 100,
        'category': 'Running', 'description': 'Demo', 'image_url': 'shoe.jpg',
        'price_cents': 10000, 'sale_price_cents': 10000, 'discount': 0,
        'sizes': {'42': 2},
      },
    ]);
    await store.saveCart(const [CartLine(1, 42, 2)]);
    await store.saveFavorites({1});
    await store.saveCartStoreId(3);
    final restored = LocalStore(prefs);
    expect(restored.darkMode, true);
    expect(restored.catalog.single['name'], 'Sneaker');
    expect(restored.catalog.single['price'], isA<double>());
    expect(restored.cart.single.quantity, 2);
    expect(restored.favorites, {1});
    expect(restored.cartStoreId, 3);
  });

  test('Invalid saved catalog does not crash', () async {
    SharedPreferences.setMockInitialValues({'sneakerhub.catalog.v1': 'invalid'});
    final store = LocalStore(await SharedPreferences.getInstance());
    expect(store.catalog, isEmpty);
  });

  test('Incomplete product in valid JSON does not break the catalog', () async {
    SharedPreferences.setMockInitialValues({'sneakerhub.catalog.v1': '[{"id":1}]'});
    final store = LocalStore(await SharedPreferences.getInstance());
    expect(store.catalog, isEmpty);
  });
}
