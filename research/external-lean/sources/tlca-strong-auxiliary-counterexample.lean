import Strong.David.System

namespace Strong.David.Peak
open Term

def Normal (a : Term) := ∀ {b}, ¬ Aux true a b

theorem normal_var (y : Nat) : Normal (var y) := by
  intro b h
  generalize e : var y = a at h
  cases h <;> try cases e
  next x a _ _ =>
    exact shape_noVar (e.symm ▸ block_shape x a)

theorem normal_S : Normal S := by
  intro b h
  generalize e : S = a at h
  cases h <;> try cases e
  next x a _ _ =>
    have f : Shape S := e.symm ▸ block_shape x a
    cases f

theorem normal_I : Normal I := by
  intro b h
  generalize e : I = a at h
  cases h <;> try cases e
  next x a _ g =>
    cases a with
    | var y =>
      rw [block] at e
      split at e
      · exact normal_var _ g
      · cases e
    | app a b => rw [block] at e; split at e <;> cases e
    | _ => cases e

theorem normal_K : Normal K := by
  intro b h
  generalize e : K = a at h
  cases h <;> try cases e
  next x a _ _ =>
    have f : Shape K := e.symm ▸ block_shape x a
    cases f

theorem normal_KI : Normal (K ◇ I) := by
  intro b h
  generalize e : K ◇ I = a at h
  cases h <;> try cases e
  · next g => exact normal_K g
  · next g => exact normal_I g
  · next x a _ g =>
      cases a with
      | var y => exact normal_var _ g
      | I => exact normal_I g
      | app a b => rw [block] at e; split at e <;> cases e
      | _ => cases e

theorem normal_prefix : Normal (S ◇ (K ◇ I)) := by
  intro b h
  generalize e : S ◇ (K ◇ I) = a at h
  cases h <;> try cases e
  · next g => exact normal_S g
  · next g => exact normal_KI g
  · next x a _ _ =>
      have f : Shape (S ◇ (K ◇ I)) := e.symm ▸ block_shape x a
      cases f

theorem normal_right (y : Nat) : Normal (S ◇ (K ◇ I) ◇ var y) := by
  intro b h
  generalize e : S ◇ (K ◇ I) ◇ var y = a at h
  cases h <;> try cases e
  · next g => exact normal_prefix g
  · next g => exact normal_var _ g
  · next x a _ _ =>
      have f : Shape (S ◇ (K ◇ I) ◇ var y) := e.symm ▸ block_shape x a
      cases f with
      | s _ hy => exact shape_noVar hy

def source := S ◇ (K ◇ I) ◇ (S ◇ (K ◇ var 0) ◇ I)
def other := S ◇ (K ◇ I) ◇ var 0

theorem to_var : Star (Aux true) source (var 0) := by
  have h : Aux true (I ◇ (var 0 ◇ var 1)) (var 0 ◇ var 1) := .i
  exact .cons (.abs 1 h) (.single (.shrink rfl))

theorem to_other : Aux true source other := .right (.shrink rfl)

theorem fixed {a b} (n : Normal a) (h : Star (Aux true) a b) : a = b := by
  cases h with
  | refl => rfl
  | cons g _ => exact False.elim (n g)

/-- Theorem 13 of arXiv:0905.2545v1 fails for the contextual reading of Definition 10. -/
theorem not_confluent : ¬ Confluent (Aux true) := by
  intro h
  obtain ⟨d, h₁, h₂⟩ := h to_var (.single to_other)
  have e := (fixed (normal_var 0) h₁).trans (fixed (normal_right 0) h₂).symm
  cases e

/-- The original relation can still reduce the second endpoint. -/
theorem strong_join : Red other (var 0) := by
  have h : Red (other ◇ var 1) (var 0 ◇ var 1) :=
    .cons .s (.cons (.left .k) (.single .i))
  exact Red.ext (x := 1) rfl rfl h

end Strong.David.Peak
