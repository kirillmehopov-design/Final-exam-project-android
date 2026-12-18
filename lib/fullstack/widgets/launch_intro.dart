part of '../shop_ui.dart';

class LaunchIntro extends StatelessWidget {
  const LaunchIntro({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0.0, end: 1.0),
      duration: const Duration(milliseconds: 1250),
      child: child,
      builder: (context, progress, page) => Stack(fit: StackFit.expand, children: [
        page!,
        if (progress < 1)
        AbsorbPointer(
          child: ColoredBox(
            color: const Color(0xff141414),
            child: Center(
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  Image.asset('assets/launch.webp', width: 300, height: 150),
                  const SizedBox(height: 24),
                  const Text('SNEAKERHUB.', style: TextStyle(
                    color: Color(0xffd4f45b), fontSize: 30,
                    fontWeight: FontWeight.w900, letterSpacing: -1,
                    decoration: TextDecoration.none,
                  )),
                ]),
              ),
            ),
          ),
        ),
      ]),
    );
  }
}
