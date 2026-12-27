import Strong.Choices
import Strong.David.Commutation

/-! David's equivalence theorem and a replacement for the transfer through
unrestricted auxiliary confluence. Each development is an actual path in
the auxiliary system. The marked expansions of both ends have an auxiliary
join which is also a strong join of the original ends. -/

namespace Strong
open Term

/-- A finite zigzag, with no confluence assumption. -/
inductive Converts (R : Term → Term → Prop) : Term → Term → Prop where
  | refl {a} : Converts R a a
  | step {a b} : R a b → Converts R a b
  | rev {a b} : Converts R a b → Converts R b a
  | trans {a b c} : Converts R a b → Converts R b c → Converts R a c

namespace Converts
variable {R T : Term → Term → Prop} {a b : Term}

theorem many (h : Star R a b) : Converts R a b := by
  induction h with
  | refl => exact .refl
  | cons g _ ih => exact .trans (.step g) ih

theorem bind (f : Term → Term) (p : ∀ {x y}, R x y → Converts T (f x) (f y))
    (h : Converts R a b) : Converts T (f a) (f b) := by
  induction h with
  | refl => exact .refl
  | step g => exact p g
  | rev _ ih => exact .rev ih
  | trans _ _ ih ig => exact .trans ih ig

end Converts

theorem Joinable.converts {a b} (h : Joinable a b) : Converts Step a b := by
  obtain ⟨_, p, q⟩ := h
  exact .trans (.many p) (.rev (.many q))

namespace David

theorem aux_app {a b c d} (f : Star (Aux true) a b) (g : Star (Aux true) c d) :
    Star (Aux true) (a ◇ c) (b ◇ d) :=
  (Star.lift (· ◇ c) Aux.left f).trans (Star.lift (b ◇ ·) Aux.right g)

/-- The auxiliary half of Lemma 11 needs only the shrink rule in contexts. -/
theorem block_to_br_eta (x : Nat) (a : Term) : Star Eta43 (block x a) (br x a) := by
  induction a with
  | app a b ia ib =>
    rw [block, br]; split
    · exact .refl
    · split
      · next h =>
          rw [block_fresh h.1, h.2]
          have e : block x (var x) = I := by simp [block]
          rw [e]
          exact .single .shrink
      · exact (Star.lift (fun t => S ◇ t ◇ block x b) (fun h => Eta43.left (.right h)) ia).trans
          (Star.lift (S ◇ br x a ◇ ·) Eta43.right ib)
  | _ => exact .refl

theorem block_to_br (x : Nat) (a : Term) : Star (Aux true) (block x a) (br x a) :=
  Star.lift id Eta43.includeAux (block_to_br_eta x a)

theorem into_aux {a b} (h : Step a b) : Converts (Aux true) a b := by
  induction h with
  | i => exact .step .i
  | k => exact .step .k
  | s => exact .step .s
  | left _ ih => exact Converts.bind (· ◇ _) (fun p => .step (.left p)) ih
  | right _ ih => exact Converts.bind (_ ◇ ·) (fun p => .step (.right p)) ih
  | abs x _ ih =>
    exact .trans (.rev (.many (block_to_br x _)))
      (.trans (Converts.bind (block x) (fun p => .step (.abs x p)) ih) (.many (block_to_br x _)))

/-- David's Theorem 12 survives. The two reductions generate the same equations.
Neither confluence theorem is used in this proof. -/
theorem same_equations {a b} : Converts Step a b ↔ Converts (Aux true) a b := by
  constructor
  · exact Converts.bind id into_aux
  · exact Converts.bind id (fun d => d.sound.converts)

/-- Readback is itself an auxiliary contraction sequence, even in Definition 43. -/
theorem Code.shrink {a u} (h : Code a u) : Star Eta43 a u := by
  induction h with
  | v => exact .refl
  | @app a b c d _ _ ia ib =>
    exact (Star.lift (· ◇ c) Eta43.left ia).trans (Star.lift (b ◇ ·) Eta43.right ib)
  | abs x _ ih =>
    exact (Star.lift (block x) (Eta43.abs x) ih).trans (block_to_br_eta _ _)

theorem block_apply (x : Nat) (a u : Term) :
    Star (Aux true) (block x a ◇ u) (subst x u a) := by
  induction a with
  | var y =>
    by_cases h : x = y
    · simp [block, subst, h]; exact .single .i
    · simp [block, subst, h]; exact .single .k
  | app a b ia ib =>
    rw [block, subst]
    split
    · next h =>
        rw [subst_fresh h.1, subst_fresh h.2]
        exact .single .k
    · exact .cons .s (aux_app ia ib)
  | _ => exact .single .k

/-- Intact developments select only paths allowed by Definition 10. -/
theorem Dev.aux {a b} (h : Dev a b) : Star (Aux true) a b := by
  induction h with
  | v => exact .refl
  | app _ _ ia ib => exact aux_app ia ib
  | abs x _ ih => exact Star.lift (block x) (Aux.abs x) ih
  | beta x _ _ ia ib =>
    exact (aux_app (Star.lift (block x) (Aux.abs x) ia) ib).trans (block_apply _ _ _)
  | eta _ f _ ih =>
    rw [block_eta f]
    exact .cons (.shrink rfl) ih

theorem mark_zigzag {a b} (p : Converts Step a b) : Joined (mark a) (mark b) := by
  induction p with
  | refl => exact joinMark _
  | step d => exact mark_step d
  | rev _ ih => exact ih.symm
  | trans _ _ ia ib => exact ia.trans ib

/-- A directed join after expanding the endpoints. The very same d is a
strong join before expansion. No unrestricted auxiliary confluence is used. -/
theorem repaired_transfer {a b} (p : Converts (Aux true) a b) :
    ∃ d, Red a d ∧ Red b d ∧ Star (Aux true) (mark a) d ∧ Star (Aux true) (mark b) d := by
  obtain ⟨c, f, g⟩ := (mark_zigzag (same_equations.mpr p)).meet
  obtain ⟨d, hd, r⟩ := devReadback f (readMark a)
  obtain ⟨e, he, s⟩ := devReadback g (readMark b)
  rw [← hd.unique he] at s
  have last : Star (Aux true) c d := Star.lift id Eta43.includeAux hd.shrink
  exact ⟨d, r, s, (Star.bind id Dev.aux f).trans last, (Star.bind id Dev.aux g).trans last⟩

/-- The auxiliary formulation of the development proof. -/
theorem confluence_via_auxiliary : Confluent Step := by
  intro t a b p q
  have peak : Converts Step a b := .trans (.rev (.many p)) (.many q)
  obtain ⟨d, r, s, _⟩ := repaired_transfer (same_equations.mp peak)
  exact ⟨d, r, s⟩

namespace Peak

/-- A variable at the head keeps the two argument positions independent. -/
private theorem slots {a b t} (p : Star (Aux true) (var 2 ◇ a ◇ b) t) :
    ∃ u v, t = var 2 ◇ u ◇ v ∧ Star (Aux true) a u ∧ Star (Aux true) b v := by
  generalize e : var 2 ◇ a ◇ b = s at p
  induction p generalizing a b with
  | refl => exact ⟨_, _, e.symm, .refl, .refl⟩
  | cons g rest ih =>
    cases g <;> try cases e
    · next h =>
      generalize f : var 2 ◇ a = l at h
      cases h <;> try cases f
      · next k => exact (normal_var _ k).elim
      · next k =>
        obtain ⟨_, _, r, i, j⟩ := ih rfl
        exact ⟨_, _, r, .cons k i, j⟩
      · next x t _ _ =>
        have bad : Shape (var 2 ◇ a) := f.symm ▸ block_shape x t
        cases bad
    · next h =>
      obtain ⟨_, _, r, i, j⟩ := ih rfl
      exact ⟨_, _, r, i, .cons h j⟩
    · next x t _ _ =>
      have bad : Shape (var 2 ◇ a ◇ b) := e.symm ▸ block_shape x t
      cases bad

/-- Even choosing which endpoint to mark after seeing the fork can fail.
Use two copies of the same fork, with the arms in opposite orders. -/
theorem both_marks_needed :
    ∃ s a b, Star (Aux true) s a ∧ Star (Aux true) s b ∧
      ¬ (∃ d, Star (Aux true) (mark a) d ∧ Star (Aux true) b d) ∧
      ¬ (∃ d, Star (Aux true) a d ∧ Star (Aux true) (mark b) d) := by
  have swap := Star.single to_other
  refine ⟨var 2 ◇ source ◇ source, var 2 ◇ var 0 ◇ other, var 2 ◇ other ◇ var 0,
    aux_app (aux_app .refl to_var) swap, aux_app (aux_app .refl swap) to_var, ?_, ?_⟩
  · rintro ⟨_, l, r⟩
    obtain ⟨_, _, rfl, p, _⟩ := slots l
    obtain ⟨_, _, e, q, _⟩ := slots r
    cases e
    cases (fixed (normal_var 0) p).trans (fixed (normal_right 0) q).symm
  · rintro ⟨_, l, r⟩
    obtain ⟨_, _, rfl, _, p⟩ := slots l
    obtain ⟨_, _, e, _, q⟩ := slots r
    cases e
    cases (fixed (normal_right 0) p).trans (fixed (normal_var 0) q).symm

end Peak

end David
end Strong
