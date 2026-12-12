<script>
  import logoFull from '$assets/logo-full.svg';
  import { createQuery } from '@tanstack/svelte-query';
  import SignupForm from '$lib/components/forms/signup/Signup.svelte';
  import { client } from '$proto';

  // const query = createQuery(() => ({
  // 	queryKey: ["say"],
  // 	queryFn: async () =>
  // 		await client.say({
  // 			sentence: "I feel happy. Tell me about yourself",
  // 		}),
  // }));
  let a = 25;
</script>

<svelte:head>
  <title>Sparkly</title>
</svelte:head>

<div class="flex min-h-svh flex-col items-center justify-center gap-6 bg-muted p-6 md:p-10">
  <div class="flex w-full max-w-sm flex-col gap-6">
    <img
      src={logoFull}
      alt="Sparkly"
      width="1044"
      height="327"
      class="h-9 w-auto self-center invert dark:invert-0"
    />
    <SignupForm />
  </div>
</div>
