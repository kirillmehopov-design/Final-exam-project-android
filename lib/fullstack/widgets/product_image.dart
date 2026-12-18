part of '../shop_ui.dart';

Widget photo(String url, {double height = 170}) => shopImage(
  url,
  height: height,
  width: double.infinity,
  fit: BoxFit.contain,
  errorBuilder: (_, __, ___) => Container(
    height: height,
    color: SneakerDesign.imageSurface,
    alignment: Alignment.center,
    child: const Icon(Icons.image_not_supported_outlined,
      size: 36, color: SneakerDesign.muted),
  ),
);

Widget shopImage(String url, {
  double? height,
  double? width,
  BoxFit? fit,
  Alignment alignment = Alignment.center,
  required ImageErrorWidgetBuilder errorBuilder,
}) => Builder(builder: (context) {
  // Recreate failed image requests after a successful catalog refresh.
  final products = context.select((ShopCubit shop) => shop.state.products);
  return Image(
    key: ObjectKey(products),
    image: CachedNetworkImageProvider(url),
    height: height, width: width, fit: fit, alignment: alignment,
    errorBuilder: errorBuilder,
  );
});
