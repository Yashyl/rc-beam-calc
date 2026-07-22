"""
main.py
Menu for the RC beam calculator.

1. Enter beam data
2. Design the beam (bending, shear, torsion)
3. Save inputs to a file
4. Load inputs from a file
5. Exit
"""

from beam import Beam


def ask_number(question):
    """Keep asking until the user types a valid number."""
    while True:
        answer = input(question).strip()
        try:
            value = float(answer)
            if value < 0:
                print("  Cannot be negative, try again.")
            else:
                return value
        except ValueError:
            print("  That is not a number, try again.")


def enter_beam():
    print("\n--- ENTER BEAM DATA ---")
    b = ask_number("Width b (mm): ")
    h = ask_number("Depth h (mm): ")
    cover = ask_number("Cover to stirrups (mm): ")
    fcu = ask_number("Concrete strength fcu (MPa): ")
    fy = ask_number("Main steel fy (MPa): ")
    fyv = ask_number("Stirrup steel fyv (MPa): ")
    M = ask_number("Ultimate moment M (kNm): ")
    V = ask_number("Ultimate shear V (kN): ")
    T = ask_number("Ultimate torsion T (kNm): ")
    bar_dia = ask_number("Main bar diameter (mm): ")
    stirrup_dia = ask_number("Stirrup diameter (mm): ")

    new_beam = Beam(b, h, cover, fcu, fy, fyv, M, V, T, bar_dia, stirrup_dia)
    print("\nBeam created:")
    print(new_beam.describe())
    return new_beam


def show_results(the_beam):
    print("\n========== DESIGN RESULTS (SANS 10100-1) ==========")
    print(the_beam.describe())
    for heading, table in the_beam.design_all().items():
        print("\n--- " + heading + " ---")
        for label, value in table.items():
            print(" ", label, "=", value)
    print("===================================================")


def main():
    the_beam = None

    while True:
        print("\n==== RC BEAM CALCULATOR ====")
        print("1. Enter beam data")
        print("2. Design the beam")
        print("3. Save inputs to file")
        print("4. Load inputs from file")
        print("5. Exit")
        choice = input("Choose 1-5: ").strip()

        if choice == "1":
            the_beam = enter_beam()

        elif choice == "2":
            if the_beam is None:
                print("No beam yet - use option 1 or 4 first.")
            else:
                show_results(the_beam)

        elif choice == "3":
            if the_beam is None:
                print("No beam yet - nothing to save.")
            else:
                filename = input("File name to save (e.g. beam1.json): ").strip()
                the_beam.save(filename)
                print("Saved to " + filename)

        elif choice == "4":
            filename = input("File name to load: ").strip()
            try:
                the_beam = Beam.load(filename)
                print("Loaded beam:")
                print(the_beam.describe())
            except FileNotFoundError:
                print("File not found: " + filename)

        elif choice == "5":
            print("Goodbye.")
            break

        else:
            print("Please choose 1 to 5.")


if __name__ == "__main__":
    main()
