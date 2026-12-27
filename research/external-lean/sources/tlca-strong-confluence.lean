import Strong.Minari.Elimination

namespace Strong.Minari
open Term

/-- The full analytic system with atomic reflexivity. Cuts may occur
inside all rules, in particular under extensionality. -/
inductive WithCut : Term → Term → Prop where
  | var (x : Nat) : WithCut (Term.var x) (Term.var x)
  | i : WithCut I I
  | k : WithCut K K
  | s : WithCut S S
  | app {a b c d} : WithCut a b → WithCut c d → WithCut (a ◇ c) (b ◇ d)
  | left {a b c} : Head a b → WithCut b c → WithCut a c
  | right {a b c} : WithCut c b → Head a b → WithCut c a
  | ext {x a b} : occ x a = false → occ x b = false →
      WithCut (a ◇ Term.var x) (b ◇ Term.var x) → WithCut a b
  | trans {a b c} : WithCut a b → WithCut b c → WithCut a c

theorem WithCut.refl (a : Term) : WithCut a a := by
  induction a with
  | var x => exact .var x
  | I => exact .i
  | K => exact .k
  | S => exact .s
  | app _ _ ih ig => exact .app ih ig

theorem J.toFull {a b n} (h : J n a b) : WithCut a b := by
  induction h with
  | refl => exact WithCut.refl _
  | app _ _ ih ig => exact .app ih ig
  | left d _ ih => exact .left d ih
  | right _ d ih => exact .right ih d
  | ext ha hb _ ih => exact .ext ha hb ih

theorem eliminate {a b} (h : WithCut a b) : Analytic a b := by
  induction h with
  | var | i | k | s => exact ⟨_, .refl _⟩
  | app _ _ ih ig => exact ih.app ig
  | left d _ ih => exact ih.left d
  | right _ d ih => exact ih.right d
  | ext ha hb _ ih => exact Analytic.ext ha hb ih
  | trans _ _ ih ig => exact cut ih ig

theorem WithCut.extract {a b} (h : WithCut a b) : Join a b := by
  obtain ⟨_, d⟩ := eliminate h
  exact d.extract

theorem occ_br (x : Nat) (t : Term) : occ x (br x t) = false := by
  induction t with
  | var y =>
      by_cases h : x = y <;> simp [br, occ, h]
  | I => simp [br, occ]
  | K => simp [br, occ]
  | S => simp [br, occ]
  | app a b ia ib =>
      by_cases ha : occ x a = false
      · by_cases hb : occ x b = false
        · simp [br, occ, ha, hb]
        · by_cases hbx : b = var x
          · subst b
            simp [br, occ, ha]
          · simp [br, occ, ha, hb, hbx, ia, ib]
      · simp [br, occ, ha, ia, ib]

/-- Applying an abstracted term to its variable gives a cut-free proof directly. -/
theorem analytic_beta (x : Nat) (a : Term) : Analytic (br x a ◇ var x) a := by
  induction a with
  | var y =>
    rw [br]; split
    · next h => subst y; exact ⟨_, .left .i (.refl _)⟩
    · exact ⟨_, .left .k (.refl _)⟩
  | app a b ia ib =>
    rw [br]; split
    · exact ⟨_, .left .k (.refl _)⟩
    · split
      · next h => rw [h.2]; exact ⟨_, .refl _⟩
      · exact (ia.app ib).left .s
  | _ => exact ⟨_, .left .k (.refl _)⟩

theorem Analytic.abs (x : Nat) {a b} (p : Analytic a b) : Analytic (br x a) (br x b) :=
  Analytic.ext (occ_br x a) (occ_br x b)
    (cut (cut (analytic_beta x a) p) (analytic_symm (analytic_beta x b)))

theorem step_analytic {a b} (p : Step a b) : Analytic a b := by
  induction p with
  | i => exact ⟨_, .left .i (.refl _)⟩
  | k => exact ⟨_, .left .k (.refl _)⟩
  | s => exact ⟨_, .left .s (.refl _)⟩
  | left _ ih => exact ih.app ⟨_, .refl _⟩
  | right _ ih => exact Analytic.app ⟨_, .refl _⟩ ih
  | abs x _ ih => exact Analytic.abs x ih

theorem red_analytic {a b} (p : Red a b) : Analytic a b := by
  induction p with
  | refl => exact ⟨_, .refl _⟩
  | cons h _ ih => exact cut (step_analytic h) ih

/-- Minari's transitivity elimination and common-reduct extraction for SKI. -/
theorem confluence : Confluent Step := by
  intro t a b h₁ h₂
  obtain ⟨_, q⟩ := cut (analytic_symm (red_analytic h₁)) (red_analytic h₂)
  exact q.extract

end Strong.Minari
