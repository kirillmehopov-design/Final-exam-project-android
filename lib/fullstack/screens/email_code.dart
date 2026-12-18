part of '../shop_ui.dart';

class EmailCodePage extends StatefulWidget {
  const EmailCodePage({super.key, required this.email, required this.reset, required this.secret});
  final String email;
  final bool reset;
  final String secret;

  @override
  State<EmailCodePage> createState() => _EmailCodePageState();
}

class _EmailCodePageState extends State<EmailCodePage> {
  final code = TextEditingController();
  final password = TextEditingController();
  Timer? timer;
  int seconds = 60;
  bool busy = false;
  String? error;

  @override
  void initState() {
    super.initState();
    countdown();
  }

  void countdown() {
    seconds = 60;
    timer?.cancel();
    timer = Timer.periodic(const Duration(seconds: 1), (tick) {
      setState(() => seconds--);
      if (seconds == 0) tick.cancel();
    });
  }

  @override
  void dispose() {
    timer?.cancel();
    code.dispose();
    password.dispose();
    super.dispose();
  }

  Future<void> submit({bool resend = false}) async {
    final shop = context.read<ShopCubit>();
    final digits = code.text.trim();
    if (!resend && !RegExp(r'^[0-9]{6}$').hasMatch(digits)) {
      setState(() => error = 'Enter all six digits.');
      return;
    }
    if (!resend && widget.reset && password.text.length < 8) {
      setState(() => error = 'Use at least 8 characters.');
      return;
    }
    setState(() { busy = true; error = null; });
    try {
      if (resend) {
        await shop.requestCode(widget.email, reset: widget.reset);
        if (!mounted) return;
        code.clear();
        countdown();
      } else {
        if (widget.reset) {
          await shop.api.post('/auth/reset', {
            'email': widget.email, 'password': password.text, 'code': digits,
          });
        }
        if (!widget.reset) {
          await shop.login(widget.email, widget.secret, register: true, code: digits);
          if (shop.state.user == null) {
            if (mounted) setState(() => error = shop.state.notice ?? 'Check the code and try again.');
            return;
          }
        }
        if (mounted) Navigator.pop(context, 'done');
      }
    } catch (e) {
      if (mounted) setState(() => error = e.toString());
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('SneakerHub')),
    body: Center(child: SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 420),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(widget.reset ? 'Reset password' : 'Verify your email',
            style: Theme.of(context).textTheme.headlineMedium),
          const SizedBox(height: 12),
          Text(widget.reset
            ? 'If an account exists for ${widget.email}, check your inbox.'
            : 'Check ${widget.email} for your six-digit code.'),
          const Text('Your code expires in 5 minutes.'),
          const SizedBox(height: 24),
          TextField(controller: code, maxLength: 6, keyboardType: TextInputType.number,
            autofillHints: const [AutofillHints.oneTimeCode],
            decoration: const InputDecoration(labelText: 'Email code')),
          if (widget.reset) TextField(controller: password, obscureText: true,
            maxLength: 128, decoration: const InputDecoration(labelText: 'New password')),
          if (error != null) Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          const SizedBox(height: 12),
          FilledButton(onPressed: busy ? null : () => submit(),
            child: Text(widget.reset ? 'Save new password' : 'Verify and register')),
          TextButton(onPressed: busy || seconds > 0 ? null : () => submit(resend: true),
            child: Text(seconds > 0 ? 'Resend in ${seconds}s' : 'Resend code')),
        ]),
      ),
    )),
  );
}
