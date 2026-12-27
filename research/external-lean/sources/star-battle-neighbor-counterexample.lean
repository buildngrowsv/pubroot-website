import Pekopuzzle.Rules

namespace Pekopuzzle

private theorem length_filter_lt_of_mem {α : Type} [DecidableEq α]
    {ys : List α} {y : α} (hy : y ∈ ys) :
    (ys.filter (fun z => decide (z ≠ y))).length < ys.length := by
  induction ys with
  | nil => cases hy
  | cons a t ih =>
    simp only [List.mem_cons] at hy
    by_cases ha : a = y
    · subst ha
      have hfilt : ((a :: t).filter (fun z => decide (z ≠ a))) =
          t.filter (fun z => decide (z ≠ a)) := by
        simp
      rw [hfilt, List.length_cons]
      have hle := List.length_filter_le (fun z => decide (z ≠ a)) t
      omega
    · have ht : y ∈ t := hy.resolve_left (Ne.symm ha)
      have hlt := ih ht
      have hfilt : ((a :: t).filter (fun z => decide (z ≠ y))) =
          a :: t.filter (fun z => decide (z ≠ y)) := by
        simp [ha]
      rw [hfilt, List.length_cons, List.length_cons]
      omega

private theorem pigeonhole_rel {α β : Type} [DecidableEq β]
    (xs : List α) (ys : List β) (R : α → β → Prop)
    (hnodup : xs.Nodup)
    (hcover : ∀ x ∈ xs, ∃ y ∈ ys, R x y)
    (hinj : ∀ y x₁ x₂, R x₁ y → R x₂ y → x₁ = x₂) :
    xs.length ≤ ys.length := by
  induction xs generalizing ys with
  | nil => exact Nat.zero_le _
  | cons x xs ih =>
    simp only [List.nodup_cons] at hnodup
    rcases hnodup with ⟨hxNotMem, hxsNodup⟩
    obtain ⟨y, hyMem, hRxy⟩ := hcover x (List.mem_cons_self ..)
    let ys' := ys.filter (fun z => decide (z ≠ y))
    have hcover' : ∀ x' ∈ xs, ∃ z ∈ ys', R x' z := by
      intro x' hx'
      obtain ⟨z, hzMem, hRx'z⟩ := hcover x' (List.mem_cons_of_mem x hx')
      refine ⟨z, ?_, hRx'z⟩
      simp only [ys', List.mem_filter, decide_eq_true_eq]
      refine ⟨hzMem, ?_⟩
      intro hzy
      subst hzy
      have heq : x' = x := hinj z x' x hRx'z hRxy
      subst heq
      exact hxNotMem hx'
    have hle : xs.length ≤ ys'.length := ih ys' hxsNodup hcover'
    have hlt : ys'.length < ys.length := length_filter_lt_of_mem hyMem
    simp only [List.length_cons]
    omega

private theorem list_nodup_map_of_injOn {α β : Type} {f : α → β} {xs : List α}
    (hnodup : xs.Nodup) (hinj : ∀ a ∈ xs, ∀ b ∈ xs, f a = f b → a = b) :
    (xs.map f).Nodup := by
  induction xs with
  | nil => simp
  | cons x t ih =>
    simp only [List.nodup_cons] at hnodup
    rcases hnodup with ⟨hx, ht⟩
    simp only [List.map_cons, List.nodup_cons]
    constructor
    · intro hmem
      rw [List.mem_map] at hmem
      obtain ⟨y, hy, hfy⟩ := hmem
      have hxy : y = x := hinj y (List.mem_cons_of_mem x hy) x (List.mem_cons_self ..) hfy
      subst hxy
      exact hx hy
    · exact ih ht (fun a ha b hb =>
        hinj a (List.mem_cons_of_mem x ha) b (List.mem_cons_of_mem x hb))

/-- Every valid deduction step (Levels 1-5) preserves compatibility with every valid solution. -/
theorem step_sound {n : Nat} {b : Board n} {st₁ st₂ : BoardState n}
    (hstep : Step b st₁ st₂) {sol : Solution n}
    (hval : ValidSolution b sol) (hcomp : Compatible st₁ sol) :
    Compatible st₂ sol := by
  cases hstep with
  | placeSingle G p hpG honly =>
    apply compatible_setMark_placed hcomp
    obtain ⟨q, hqG, hqs⟩ := group_exists_placed b sol hval G
    by_cases hqp : q = p
    · subst hqp; exact hqs
    · exfalso
      have hexcl := honly q hqG hqp
      exact hcomp.2 q.1 q.2 hexcl hqs
  | excludeConflict p q hp hconf =>
    apply compatible_setMark_excluded hcomp
    intro hqs
    have hps : sol p.1 = p.2 := hcomp.1 p.1 p.2 hp
    exact valid_no_conflict b sol hval hps hqs hconf
  | groupContainment G₁ G₂ q hsub hq₂ hq₁ =>
    apply compatible_setMark_excluded hcomp
    intro hqs
    obtain ⟨p, hpG₁, hps⟩ := group_exists_placed b sol hval G₁
    have hpNotExcl : st₁ p.1 p.2 ≠ .excluded := fun hex => hcomp.2 p.1 p.2 hex hps
    have hpG₂ : inGroup b G₂ p := hsub p hpG₁ hpNotExcl
    have hpq : p = q := group_unique_placed b sol hval G₂ hpG₂ hps hq₂ hqs
    subst hpq
    exact hq₁ hpG₁
  | commonNeighbor G q hadj =>
    apply compatible_setMark_excluded hcomp
    intro hqs
    obtain ⟨p, hpG, hps⟩ := group_exists_placed b sol hval G
    have hpNotExcl : st₁ p.1 p.2 ≠ .excluded := fun hex => hcomp.2 p.1 p.2 hex hps
    have hpqAdj : isAdjacent p q := hadj p hpG hpNotExcl
    exact valid_no_conflict b sol hval hps hqs ⟨hpqAdj.1, Or.inr (Or.inr (Or.inr hpqAdj))⟩
  | commonConflict G q hconf =>
    apply compatible_setMark_excluded hcomp
    intro hqs
    obtain ⟨p, hpG, hps⟩ := group_exists_placed b sol hval G
    have hpNotExcl : st₁ p.1 p.2 ≠ .excluded := fun hex => hcomp.2 p.1 p.2 hex hps
    exact valid_no_conflict b sol hval hps hqs (hconf p hpG hpNotExcl)
  | subsetExclusion Gs₁ Gs₂ H₀ q hdisj hlen hsub hH₀ hqH₀ hqOut =>
    apply compatible_setMark_excluded hcomp
    intro hqs
    let pick : Group n → Coord n := fun G =>
      Classical.choose (group_exists_placed b sol hval G)
    have hpickSpec : ∀ G, inGroup b G (pick G) ∧ sol (pick G).1 = (pick G).2 :=
      fun G => Classical.choose_spec (group_exists_placed b sol hval G)
    let cells₁ : List (Coord n) := Gs₁.map pick
    have hcells₁Nodup : cells₁.Nodup := by
      apply list_nodup_map_of_injOn hdisj.1
      intro G hG H hH hEq
      exact Classical.byContradiction fun hne => by
        have hGpick := (hpickSpec G).1
        have hHpick := (hpickSpec H).1
        rw [hEq] at hGpick
        exact hdisj.2 G hG H hH hne (pick H) ⟨hGpick, hHpick⟩
    have hqNotMem : q ∉ cells₁ := by
      intro hmem
      rw [List.mem_map] at hmem
      obtain ⟨G, hG, hEq⟩ := hmem
      have hGpick := (hpickSpec G).1
      rw [hEq] at hGpick
      exact hqOut G hG hGpick
    let allCells : List (Coord n) := q :: cells₁
    have hallNodup : allCells.Nodup := List.nodup_cons.2 ⟨hqNotMem, hcells₁Nodup⟩
    let R : Coord n → Group n → Prop := fun p H => inGroup b H p ∧ sol p.1 = p.2
    have hcover : ∀ p ∈ allCells, ∃ H ∈ Gs₂, R p H := by
      intro p hp
      simp only [allCells, List.mem_cons] at hp
      rcases hp with rfl | hp'
      · exact ⟨H₀, hH₀, hqH₀, hqs⟩
      · rw [List.mem_map] at hp'
        obtain ⟨G, hG, rfl⟩ := hp'
        have hspec := hpickSpec G
        have hNotExcl : st₁ (pick G).1 (pick G).2 ≠ .excluded :=
          fun hex => hcomp.2 _ _ hex hspec.2
        obtain ⟨H, hH, hInH⟩ := hsub G hG (pick G) hspec.1 hNotExcl
        exact ⟨H, hH, hInH, hspec.2⟩
    have hinj : ∀ H p₁ p₂, R p₁ H → R p₂ H → p₁ = p₂ := by
      intro H p₁ p₂ h₁ h₂
      exact group_unique_placed b sol hval H h₁.1 h₁.2 h₂.1 h₂.2
    have hle : allCells.length ≤ Gs₂.length :=
      pigeonhole_rel allCells Gs₂ R hallNodup hcover hinj
    have hlenAll : allCells.length = Gs₁.length + 1 := by
      simp [allCells, cells₁]
    omega
  | mixedHall Gs₁ Ss₂ S₀ q hdisj hlen hsub hS₀ hqS₀ hqOut =>
    apply compatible_setMark_excluded hcomp
    intro hqs
    let pick : Group n → Coord n := fun G =>
      Classical.choose (group_exists_placed b sol hval G)
    have hpickSpec : ∀ G, inGroup b G (pick G) ∧ sol (pick G).1 = (pick G).2 :=
      fun G => Classical.choose_spec (group_exists_placed b sol hval G)
    let cells₁ : List (Coord n) := Gs₁.map pick
    have hcells₁Nodup : cells₁.Nodup := by
      apply list_nodup_map_of_injOn hdisj.1
      intro G hG H hH hEq
      exact Classical.byContradiction fun hne => by
        have hGpick := (hpickSpec G).1
        have hHpick := (hpickSpec H).1
        rw [hEq] at hGpick
        exact hdisj.2 G hG H hH hne (pick H) ⟨hGpick, hHpick⟩
    have hqNotMem : q ∉ cells₁ := by
      intro hmem
      rw [List.mem_map] at hmem
      obtain ⟨G, hG, hEq⟩ := hmem
      have hGpick := (hpickSpec G).1
      rw [hEq] at hGpick
      exact hqOut G hG hGpick
    let allCells : List (Coord n) := q :: cells₁
    have hallNodup : allCells.Nodup := List.nodup_cons.2 ⟨hqNotMem, hcells₁Nodup⟩
    let R : Coord n → Slot n → Prop := fun p S => inSlot b S p ∧ sol p.1 = p.2
    have hcover : ∀ p ∈ allCells, ∃ S ∈ Ss₂, R p S := by
      intro p hp
      simp only [allCells, List.mem_cons] at hp
      rcases hp with rfl | hp'
      · exact ⟨S₀, hS₀, hqS₀, hqs⟩
      · rw [List.mem_map] at hp'
        obtain ⟨G, hG, rfl⟩ := hp'
        have hspec := hpickSpec G
        have hNotExcl : st₁ (pick G).1 (pick G).2 ≠ .excluded :=
          fun hex => hcomp.2 _ _ hex hspec.2
        obtain ⟨S, hS, hInS⟩ := hsub G hG (pick G) hspec.1 hNotExcl
        exact ⟨S, hS, hInS, hspec.2⟩
    have hinj : ∀ S p₁ p₂, R p₁ S → R p₂ S → p₁ = p₂ := by
      intro S p₁ p₂ h₁ h₂
      exact slot_unique_placed b sol hval S h₁.1 h₁.2 h₂.1 h₂.2
    have hle : allCells.length ≤ Ss₂.length :=
      pigeonhole_rel allCells Ss₂ R hallNodup hcover hinj
    have hlenAll : allCells.length = Gs₁.length + 1 := by
      simp [allCells, cells₁]
    omega

/-- Any finite deduction chain preserves compatibility with every valid solution. -/
theorem steps_sound {n : Nat} {b : Board n} {st₁ st₂ : BoardState n}
    (hsteps : Steps b st₁ st₂) {sol : Solution n}
    (hval : ValidSolution b sol) (hcomp : Compatible st₁ sol) :
    Compatible st₂ sol := by
  induction hsteps with
  | refl => exact hcomp
  | tail _ hstep ih => exact step_sound hstep hval ih

/-- Corollary: If a deduction chain from the empty board completes to a candidate `cand`,
    then every valid solution must equal `cand` (at most one solution). -/
theorem deduction_forces_unique {n : Nat} {b : Board n} {st : BoardState n} {cand : Solution n}
    (hsteps : Steps b (initState n) st) (hdone : IsComplete st cand) :
    ∀ sol : Solution n, ValidSolution b sol → sol = cand := by
  intro sol hval
  have hcomp := steps_sound hsteps hval (initState_compatible sol)
  exact complete_forces_solution hcomp hdone

def HasUniqueSolution {n : Nat} (b : Board n) (cand : Solution n) : Prop :=
  ValidSolution b cand ∧ ∀ sol : Solution n, ValidSolution b sol → sol = cand

/-- Main theorem: Deduction completion plus a single O(n²) validity check on `cand`
    guarantees both existence and uniqueness of the solution (zero-guess solvability). -/
theorem solved_implies_unique {n : Nat} {b : Board n} {st : BoardState n} {cand : Solution n}
    (hsteps : Steps b (initState n) st) (hdone : IsComplete st cand)
    (hvalid : ValidSolution b cand) :
    HasUniqueSolution b cand :=
  ⟨hvalid, deduction_forces_unique hsteps hdone⟩

/-- Contradiction reached by sound deductions proves no valid solution exists. -/
theorem deduction_contradiction_unsat {n : Nat} {b : Board n} {st : BoardState n}
    (hsteps : Steps b (initState n) st) (hcontra : IsContradiction b st) :
    ¬ ∃ sol : Solution n, ValidSolution b sol := by
  rintro ⟨sol, hval⟩
  have hcomp := steps_sound hsteps hval (initState_compatible sol)
  exact contradiction_no_solution hval hcomp hcontra

/-! ### Counterexample: why omitting `q ≠ p` in Level 3 breaks soundness -/

private def counterexampleBoard : Board 4 where
  region r c :=
    match r.val, c.val with
    | 0, 1 => 0
    | 0, 2 => 0
    | 1, 3 => 1
    | 2, 0 => 2
    | 3, 2 => 3
    | 0, _ => 1
    | 1, _ => 2
    | 2, _ => 3
    | _, _ => 3

private def counterexampleSol : Solution 4 :=
  fun r =>
    match r.val with
    | 0 => 1
    | 1 => 3
    | 2 => 0
    | _ => 2

private theorem counterexampleSol_valid :
    ValidSolution counterexampleBoard counterexampleSol := by
  apply isValidSolutionB_sound
  decide

/-- A concrete valid 4x4 board and valid solution where the buggy common-neighbor rule
    (using `isAdjacentBuggy` without `q ≠ p`) excludes a true solution cell. -/
theorem buggy_common_neighbor_unsound :
    ∃ (b : Board 4) (st st' : BoardState 4) (sol : Solution 4),
      ValidSolution b sol ∧
      Compatible st sol ∧
      BuggyCommonNeighborStep b st st' ∧
      ¬ Compatible st' sol := by
  refine ⟨counterexampleBoard, initState 4, setMark (initState 4) (0, 1) .excluded,
    counterexampleSol, counterexampleSol_valid, initState_compatible _, ?_, ?_⟩
  · apply BuggyCommonNeighborStep.commonNeighborBuggy (initState 4) (.reg 0) (0, 1)
    intro p hpG _
    rcases p with ⟨⟨r, hr⟩, ⟨c, hc⟩⟩
    have hr' : r = 0 ∨ r = 1 ∨ r = 2 ∨ r = 3 := by omega
    have hc' : c = 0 ∨ c = 1 ∨ c = 2 ∨ c = 3 := by omega
    rcases hr' with rfl | rfl | rfl | rfl <;> rcases hc' with rfl | rfl | rfl | rfl <;>
      simp [inGroup, counterexampleBoard, isAdjacentBuggy, natDist] at hpG ⊢
    · exact absurd hpG (by decide)
    · exact absurd hpG (by decide)
  · intro hcomp
    have hexcl : setMark (initState 4) (0, 1) .excluded 0 1 = .excluded := by
      simp [setMark]
    have hne := hcomp.2 0 1 hexcl
    exact hne rfl

end Pekopuzzle
