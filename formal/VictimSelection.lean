import Std
namespace VictimSelection

/-- Select the first maximum score. This is an abstract list operation,
    not a proof of the native implementation or kernel memory safety. -/
def choose : List Int → Option (Nat × Int)
  | [] => none
  | x :: xs =>
    match choose xs with
    | none => some (0, x)
    | some (i, s) =>
      if x >= s then some (0, x) else some (i + 1, s)

theorem choose_bound (xs : List Int) (i : Nat) (v : Int)
    (h : choose xs = some (i, v)) : i < xs.length := by
  induction xs generalizing i v with
  | nil => simp [choose] at h
  | cons x xs ih =>
    simp only [List.length_cons]
    cases he : choose xs with
    | none =>
      simp only [choose, he, Option.some.injEq, Prod.mk.injEq] at h
      obtain ⟨hi, hv⟩ := h
      omega
    | some p =>
      obtain ⟨j, s⟩ := p
      by_cases hc : x >= s
      · simp only [choose, he, ite_eq_left hc, Option.some.injEq, Prod.mk.injEq] at h
        obtain ⟨hi, hv⟩ := h
        omega
      · simp only [choose, he, ite_eq_right hc, Option.some.injEq, Prod.mk.injEq] at h
        obtain ⟨hi, hv⟩ := h
        have hj : j < xs.length := ih j s he
        omega

theorem choose_nonempty (x : Int) (xs : List Int) :
    choose (x :: xs) ≠ none := by
  cases he : choose xs with
  | none => simp [choose, he]
  | some p =>
    obtain ⟨j, s⟩ := p
    by_cases hc : x >= s <;> simp [choose, he, hc]

/-- Reject invalid output, or use the oldest candidate (index 0).
    An empty candidate set cannot be used. -/
def checked (n : Nat) (proposed : Option Nat) : Option Nat :=
  if n = 0 then none else
    match proposed with
    | none => some 0
    | some i => if i < n then some i else some 0

theorem checked_bound (n i : Nat) (p : Option Nat)
    (h : checked n p = some i) : i < n := by
  by_cases hn : n = 0
  · simp [checked, hn] at h
  · cases p with
    | none =>
      simp [checked, hn] at h
      omega
    | some j =>
      by_cases hj : j < n
      · simp [checked, hn, hj] at h
        omega
      · simp [checked, hn, hj] at h
        omega

theorem checked_empty (p : Option Nat) : checked 0 p = none := by
  simp [checked]

theorem checked_fallback (n : Nat) (h : n > 0) :
    checked n none = some 0 := by
  simp [checked, Nat.ne_of_gt h]
end VictimSelection
