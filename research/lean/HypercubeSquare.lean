namespace Pubroot

/-- Edges among vertices 0 through 4, in lexicographic order:
    01, 02, 03, 04, 12, 13, 14, 23, 24, 34.
    The red edges form the pentagon 0–1–2–3–4–0. -/
def pentagon : Nat := 1 + 8 + 16 + 128 + 512

/-- The three distinct four-cycles on each four-vertex subset.
    Each tuple lists the four edge indices in cyclic order. -/
def squares : List (Nat × Nat × Nat × Nat) := [
  (0, 4, 7, 2), (0, 5, 7, 1), (1, 4, 5, 2),  -- 0, 1, 2, 3
  (0, 4, 8, 3), (0, 6, 8, 1), (1, 4, 6, 3),  -- 0, 1, 2, 4
  (0, 5, 9, 3), (0, 6, 9, 2), (2, 5, 6, 3),  -- 0, 1, 3, 4
  (1, 7, 9, 3), (1, 8, 9, 2), (2, 7, 8, 3),  -- 0, 2, 3, 4
  (4, 7, 9, 6), (4, 8, 9, 5), (5, 7, 8, 6)   -- 1, 2, 3, 4
]

def red (coloring edge : Nat) : Bool := (coloring >>> edge) % 2 == 1

def monochromaticSquare (coloring : Nat) : Bool :=
  squares.any fun (a, b, c, d) =>
    let first := red coloring a
    (red coloring b == first) && (red coloring c == first) && (red coloring d == first)

/-- This coloring of the complete graph on five vertices has no
    monochromatic square, the two-dimensional cube. -/
theorem cubeSquareWitness : monochromaticSquare pentagon = false := by
  exact Eq.refl false

end Pubroot
