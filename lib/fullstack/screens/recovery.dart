part of '../shop_ui.dart';

class RecoveryPage extends StatefulWidget {
  const RecoveryPage({super.key, this.email = '', this.create = false});
  final String email;
  final bool create;

  @override
  State<RecoveryPage> createState() => _RecoveryPageState();
}

class _RecoveryPageState extends State<RecoveryPage> {
  late final email = TextEditingController(text: widget.email);
  final code = TextEditingController();
  final password = TextEditingController();
  String? savedCode;
  String? error;
  bool busy = false;

  @override
  void dispose() {
    email.dispose();
    code.dispose();
    password.dispose();
    super.dispose();
  }

  Future<void> submit() async {
    final api = context.read<ShopCubit>().api;
    setState(() { busy = true; error = null; });
    try {
      if (widget.create) {
        final result = await api.post('/auth/recovery-code');
        if (mounted) setState(() => savedCode = result['code'] as String);
        return;
      }
      if (email.text.trim().isEmpty || code.text.trim().isEmpty) {
        throw const ApiException('Enter your email and recovery code.');
      }
      if (password.text.length < 8) {
        throw const ApiException('Use at least 8 characters.');
      }
      await api.post('/auth/reset', {
        'email': email.text.trim(), 'code': code.text.trim(), 'password': password.text,
      });
      if (mounted) Navigator.pop(context, email.text.trim());
    } catch (e) {
      if (mounted) setState(() => error = e.toString());
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(widget.create ? 'Recovery code' : 'Reset password')),
    body: Center(child: SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 420),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          if (widget.create) ...[
            const Text('Save this single-use code in your password manager. '
              'Creating a new code replaces the old one.'),
            if (savedCode != null) ...[
              const SizedBox(height: 20),
              SelectableText(savedCode!, style: const TextStyle(
                fontFamily: 'monospace', fontSize: 18, fontWeight: FontWeight.bold)),
              const SizedBox(height: 12),
              const Text('You will only see this code once. Do not share it.'),
            ],
          ] else ...[
            const Text('Enter the code you saved from Account → Recovery code. '
              'After signing in, create a new code.'),
            const SizedBox(height: 20),
            TextField(controller: email, keyboardType: TextInputType.emailAddress,
              decoration: const InputDecoration(labelText: 'Email address')),
            const SizedBox(height: 12),
            TextField(controller: code, autocorrect: false, enableSuggestions: false,
              decoration: const InputDecoration(labelText: 'Recovery code')),
            const SizedBox(height: 12),
            TextField(controller: password, obscureText: true, maxLength: 128,
              decoration: const InputDecoration(labelText: 'New password')),
          ],
          if (error != null) Text(error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          const SizedBox(height: 18),
          if (savedCode == null)
            FilledButton(onPressed: busy ? null : submit,
              child: Text(widget.create ? 'Create recovery code' : 'Save new password')),
        ]),
      ),
    )),
  );
}
