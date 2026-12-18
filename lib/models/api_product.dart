class ApiProduct {
  final int id;
  final String name;
  final String brand;
  final double price;
  final String imageUrl;

  const ApiProduct({
    required this.id,
    required this.name,
    required this.brand,
    required this.price,
    required this.imageUrl,
  });

  factory ApiProduct.fromJson(Map<String, dynamic> json) {
    return ApiProduct(
      id: (json['id'] as num).toInt(),
      name: json['name'] as String,
      brand: json['brand'] as String,
      price: (json['price'] as num).toDouble(),
      imageUrl: json['image_url'] as String,
    );
  }

  static Map<String, dynamic> normalize(Map<String, dynamic> json) {
    final normalized = Map<String, dynamic>.from(json);
    normalized['price'] ??= (json['sale_price_cents'] as num) / 100.0;
    final product = ApiProduct.fromJson(normalized);
    normalized['id'] = product.id;
    normalized['price'] = product.price;
    for (final key in ['price_cents', 'sale_price_cents', 'discount']) {
      normalized[key] = (json[key] as num).toInt();
    }
    final sizes = json['sizes'];
    if (json['category'] is! String || json['description'] is! String ||
        sizes is! Map<String, dynamic> ||
        sizes.entries.any((e) => int.tryParse(e.key) == null || e.value is! num)) {
      throw const FormatException('Invalid product');
    }
    return normalized;
  }
}
