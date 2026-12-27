namespace Pubroot

/-- Sum the odd numbers 1, 3, ..., 2n - 1, starting with the empty sum. -/
def oddSum : Nat → Nat
  | 0 => 0
  | n + 1 => oddSum n + (2 * n + 1)

/-- The first n positive odd numbers sum to the square of n. -/
theorem sumFirstOdds (n : Nat) : oddSum n = n * n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    change oddSum n + (2 * n + 1) = _
    rw [ih, Nat.two_mul, Nat.succ_mul, Nat.mul_succ]
    rw [Nat.add_assoc n n 1, Nat.add_assoc (n * n) n (n + 1)]

end Pubroot
