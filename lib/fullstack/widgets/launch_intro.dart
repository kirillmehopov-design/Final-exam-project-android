part of '../shop_ui.dart';

class LaunchIntro extends StatelessWidget {
  const LaunchIntro({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    if (MediaQuery.disableAnimationsOf(context)) return child;
    final dark = Theme.of(context).brightness == Brightness.dark;
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0.0, end: 1.0),
      duration: const Duration(milliseconds: 1250),
      child: child,
      builder: (context, progress, page) {
        if (progress == 1) return page!;
        final zoom = const Interval(0, .62, curve: Curves.easeOutCubic)
            .transform(progress);
        final title = const Interval(.4, .7).transform(progress);
        final fade = const Interval(.8, 1).transform(progress);
        return Stack(fit: StackFit.expand, children: [
          page!,
          AbsorbPointer(
            child: Opacity(
              opacity: 1 - fade,
              child: ColoredBox(
                color: dark ? const Color(0xff141414) : const Color(0xfff6f6ef),
                child: Center(
                  child: FittedBox(
                    fit: BoxFit.scaleDown,
                    child: Column(mainAxisSize: MainAxisSize.min, children: [
                      Transform.scale(
                        scale: 1 + 12 * (1 - zoom),
                        child: const CircleAvatar(
                          radius: 56,
                          backgroundColor: Color(0xffd4f45b),
                          child: Icon(Icons.auto_awesome, size: 60, color: Colors.black),
                        ),
                      ),
                      const SizedBox(height: 18),
                      Opacity(
                        opacity: title,
                        child: Text('SNEAKERHUB.', style: TextStyle(
                          color: dark ? Colors.white : Colors.black,
                          fontSize: 28, fontWeight: FontWeight.w900, letterSpacing: -1,
                          decoration: TextDecoration.none,
                        )),
                      ),
                    ]),
                  ),
                ),
              ),
            ),
          ),
        ]);
      },
    );
  }
}
