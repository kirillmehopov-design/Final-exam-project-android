import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:lab10_from_lab9/fullstack/api_client.dart';
import 'package:lab10_from_lab9/fullstack/shop_cubit.dart';
import 'package:lab10_from_lab9/providers/local_store.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('Temporary network failure keeps the session and retry restores it', () async {
    SharedPreferences.setMockInitialValues({});
    final store = LocalStore(await SharedPreferences.getInstance());
    var productRequests = 0;
    var offline = true;
    final api = ApiClient(client: MockClient((request) async {
      if (offline) throw http.ClientException('Offline');
      final Object body;
      switch (request.url.path) {
        case '/products':
          productRequests++;
          body = [];
          break;
        case '/orders':
        case '/notifications':
        case '/favorites':
          body = [];
          break;
        case '/me':
          body = {'id': 1, 'email': 'customer@example.test', 'role': 'customer'};
          break;
        default:
          return http.Response('{}', 404);
      }
      return http.Response(jsonEncode(body), 200);
    }));
    api.token = 'test-session';
    final cubit = ShopCubit(api, store);
    addTearDown(cubit.close);
    await cubit.initialize();
    expect(cubit.state.catalogError, isNotNull);
    expect(api.token, 'test-session');
    offline = false;
    await cubit.retryCatalog();
    expect(cubit.state.catalogError, isNull);
    expect(productRequests, 1);
    expect(cubit.state.user?['role'], 'customer');
  });

  test('Expired session is cleared on HTTP 401', () async {
    SharedPreferences.setMockInitialValues({});
    final store = LocalStore(await SharedPreferences.getInstance());
    final api = ApiClient(client: MockClient((request) async {
      if (request.url.path == '/products') return http.Response('[]', 200);
      return http.Response('{"detail":"Unauthorized"}', 401);
    }));
    api.token = 'expired-session';
    await store.saveFavorites({1});
    final cubit = ShopCubit(api, store);
    addTearDown(cubit.close);
    cubit.addToCart(1, 42, storeId: 3);
    await cubit.initialize();
    expect(cubit.state.cart, isEmpty);
    expect(store.cart, isEmpty);
    expect(store.cartStoreId, isNull);
    expect(store.favorites, isEmpty);
    expect(api.token, isNull);
    expect(cubit.state.user, isNull);
  });

  test('A failed order does not show a catalog error', () async {
    SharedPreferences.setMockInitialValues({});
    final store = LocalStore(await SharedPreferences.getInstance());
    final api = ApiClient(client: MockClient((request) async =>
        http.Response('{"detail":"Out of stock"}', 409)));
    final cubit = ShopCubit(api, store);
    addTearDown(cubit.close);
    cubit.addToCart(1, 42);
    await cubit.checkout('Almaty, test', '', false);
    expect(cubit.state.notice, 'Out of stock');
    expect(cubit.state.cart, hasLength(1));
    expect(cubit.state.catalogError, isNull);
  });
}
