import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../lib/fullstack/api_client.dart';
import '../lib/fullstack/shop_cubit.dart';
import '../lib/providers/local_store.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('Temporary network failure keeps the session and retry restores it', () async {
    SharedPreferences.setMockInitialValues({});
    final store = LocalStore(await SharedPreferences.getInstance());
    var offline = true;
    final api = ApiClient(client: MockClient((request) async {
      if (offline) throw http.ClientException('Offline');
      final Object body;
      switch (request.url.path) {
        case '/products':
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
    final cubit = ShopCubit(api, store);
    addTearDown(cubit.close);
    await cubit.initialize();
    expect(api.token, isNull);
    expect(cubit.state.user, isNull);
  });
}
