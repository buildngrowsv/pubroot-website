import Strong.Minari
import Strong.David.Auxiliary

namespace Strong
open Term

namespace Minari

theorem iff_join {a b} : Analytic a b ↔ Joinable a b := by
  constructor
  · rintro ⟨_, h⟩; exact h.extract
  · rintro ⟨_, p, q⟩
    exact cut (red_analytic p) (analytic_symm (red_analytic q))

theorem iff_conversion {a b} : Analytic a b ↔ Converts Step a b := by
  constructor
  · exact fun h => (iff_join.mp h).converts
  · intro h
    induction h with
    | refl => exact ⟨_, .refl _⟩
    | step g => exact step_analytic g
    | rev _ ih => exact analytic_symm ih
    | trans _ _ ih ig => exact cut ih ig

end Minari

theorem David.iff_join {a b} :
    David.Joined (David.mark a) (David.mark b) ↔ Joinable a b := by
  constructor
  · intro h; exact h.project (David.readMark _) (David.readMark _)
  · rintro ⟨_, p, q⟩
    exact (David.mark_red p).trans (David.mark_red q).symm

/-- The two proof objects certify exactly the same pairs of original terms. -/
theorem agreement {a b} :
    Minari.Analytic a b ↔ David.Joined (David.mark a) (David.mark b) :=
  Minari.iff_join.trans David.iff_join.symm

theorem auxiliary_strong_join {a b c}
    (h : Star (David.Aux true) a b) (g : Star (David.Aux true) a c) : Joinable b c :=
  common_reduct Minari.confluence David.Aux.sound David.Aux.sound h g

end Strong
