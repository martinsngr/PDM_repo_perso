# Experimental inputs: what the model needs (checklist, 2026-11-13)

What the REV and the 1D model need from the yarn and fabric tests, with the value used until now (setup values, not measured).
Context: `NOTES_cases.md` (Plan: fabric-scale 1D model; Next steps), `NOTES_solver.md` (open issue: kr/pc models outside the solver).

## Yarn (inputs of the porous continuum)
| Quantity | Feeds | Value until now |
|---|---|---|
| Fibre diameter, fibre volume fraction in the yarn V_f | ε = 1 − V_f; Gebart K (`build_fields.py`) | 15 µm, V_f 0.5 (ε 0.5) |
| K along and across the yarn (saturated), or V_f and fibre diameter for Gebart | K tensor (Kpar, Kperp) | Gebart hex 4.2e-12 / 9.2e-13 m²; scalar 1e-11 |
| Capillary pressure pc(S), whole range: dry end (bounded by the bundle's largest pores) and near saturation (S 0.9–1, decides when gaps hold water: gap suction 0.2–0.7 kPa) | pc model and coefficients | Van Genuchten pc0 5000 Pa, m 0.5 (bundle estimate ≈ 19 kPa·cosθ) |
| Relative permeability kr(S), or unsaturated K(S) (e.g. from wicking profiles with pc(S)) | kr model | Brooks–Corey n 3 |
| Highest water saturation reached by wicking (trapped air): weigh dry, wicked, fully saturated (vacuum) | S_max | 0.999 |
| Contact angle: on the fibre material (Young) and apparent on the yarn surface, dry and wet; a fully wetting reference liquid separates geometry from wetting | θ (change H, gap menisci); pc ∝ cosθ | 60° (REV), 40° / 85° tested |
| Test liquid at the test temperature: σ, μ, ρ | fluid properties | water 0.072 N/m, 1e-3 Pa·s |

Model limits to keep in mind when fitting: the solver offers pc Van Genuchten, Brooks–Corey, Linear and kr Brooks–Corey, Van
Genuchten; `tools/coatsTimeStep` assumes Brooks–Corey kr + Van Genuchten pc (another law needs it changed); a pc bounded at the dry end
is not in the library (both laws diverge as S → 0); water and air kr end points share one keyword.

Computed route (2026-11-20): pc(S) from pore morphology at the measured fibre diameter, V_f and θ, with Gebart K and Mualem kr
(Maier et al. 2025): `NOTES_parametrization.md`. Its inputs to measure first: θ of water on PET, V_f of the yarn inside the fabric,
fibre diameter and cross-section shape. V_f, diameter and shape come together from one yarn cross-section taken from the fabric
(resin embedding, grinding, microscope, fibre centres by image processing: the procedure of Fibers 13 (2025) 48 on Maier's yarns,
added 2026-11-24); the fibre centres also feed `rev_curve` directly, so pc(S) of the real arrangement can be compared with the
random packing at the same V_f. θ is not in the image: still a separate measurement.

## Fabric (REV geometry)
- Weave, ends and picks per cm, yarn width and thickness in the fabric, crimp, fabric thickness, areal mass (the `funge.py` / TexGen
  inputs; check the TexGen gaps against the real fabric, µCT if available: the gaps carry most of the through-thickness uptake).
- The same yarn in several weaves and densities (the planned comparison).

## Validation tests (not used for calibration)
- Yarn-bundle wicking with water (Maier et al. 2025's set-up: 20 yarns in a silanised glass capillary, backlight imaging): checks
  the computed pc(S) and K of the yarn before the fabric tests. **Tried by the user (noted 2026-12-01): with water the front is not
  visible, even with backlight, and the front position is very uncertain; the user doubts a proper yarn test with a known yarn
  is feasible this way.** Options not tried (to discuss): weighing the uptake against time instead of tracking the front (a
  balance or tensiometer under the hanging yarn: no visibility needed, and the uptake is the robust quantity in the simulations
  too, `NOTES_cases.md` 2026-12-01); a contrast agent (dye or fluorescent tracer: changes σ, θ or adsorbs on the fibres, and a
  dye front can lag the water front); the electrical resistance along the yarn; infrared imaging (evaporative cooling of the wet
  part); a fully wetting oil (hexadecane, silicone oil) of known properties, for the geometry part (pc level, K) apart from θ.
  The user may have a tensiometer available (to check, 2026-12-01). Mass to expect (estimate, setup values): one yarn
  (section ~0.095 mm², ε 0.5) with the 1D uptake 6.1 mm/√s takes ~0.6 mg/√s; at the 5–10× slower PET fronts of Parada ~0.05–0.1
  mg/√s; a 20-yarn bundle 20× more.
  **Trial with Pelikan ink (user, 2026-12-01): with pure ink the front is visible, but its tracking is a bit shaky.** Points to
  settle before using it (discussed, not done): ink σ, μ, ρ and θ on PET measured (the model takes the liquid as an input: pc ∝
  σcosθ, rate ∝ √(σcosθ/μ)); whether the dye front follows the liquid front (PET takes up acid/direct dyes weakly, less lag
  expected than on cotton: to check, e.g. weighing and imaging at once, or a dilution series whose rates must follow the measured
  σcosθ/μ); the front scatter quantified (repeats, a fit of h² against t with its residuals, as the REV fronts).

## Yarn inputs without imaging (discussed 2026-12-01)
- **Fibre count and diameter from the yarn designation:** a filament yarn "167 dtex f32" has 32 filaments; 5.22 dtex per filament
  ÷ PET 1,380 kg/m³ = 3.78e-10 m² → d 21.9 µm for round fibres (Parada reports 22 µm for that yarn: the route checks). Spun
  (staple) yarns: the fibre fineness comes from the fibre specification. Non-round (e.g. trilobal) fibres need an image.
- **V_f (porosity ε = 1 − V_f), simplest first:** (1) set by the test: N fibres × fibre area ÷ bore area of the glass capillary
  (Maier's bundle set-up; nothing to measure, the choice for the validation test); (2) gravimetric: a known length saturated under
  vacuum, outside liquid removed (blot or gentle spin), weighed: pore area = water mass ÷ ρ ÷ length, V_f = fibre area ÷ (fibre
  area + pore area) (weak point: the outside liquid; first estimate for the yarn taken from the fabric, the REV input); (3) width
  and thickness under a microscope → lens or ellipse area (fuzzy edge, flattened shape in the fabric: least precise). The embedded
  cross-section stays the reference (real arrangement, fibre shape). V_f of the yarn inside the fabric (REV input) can differ from
  a loose yarn or a capillary-packed bundle (V_f of the test).

## Tensiometer available: Krüss K100 (user, 2026-12-01)
Force tensiometer (the user's description: surface tension of liquids, capillary rise of powders and fabrics). What it can give
here, from general knowledge of the instrument (to check against its manual and the accessories of this unit): σ of the test
liquids (Wilhelmy plate or ring: the ink, its dilutions); density (with a sinker, if available); the Washburn sorption method
(mass taken up against time by a sample touching the liquid: yarn, bundle or fabric strip, no front to see; m² ∝ c·ρ²σcosθ/μ·t,
the material constant c from a fully wetting liquid such as hexane or hexadecane, then θ of the other liquids); the contact angle
on a single fibre (Wilhelmy on a fibre: force ≈ π·d·σ·cosθ, ~5 µN = ~0.5 mg for 22 µm PET in water: needs a fibre holder and the
balance resolution, to check). Not from it: the viscosity μ (viscometer). Fits the model: the uptake mass against √t is what the
REV (h_eq, uptake per width) and the 1D model compare best; the fully wetting reference separates the geometry (pc level, K) from θ.
To discuss with the supervisor (user, 2026-12-01). Caveat (user): the mass comparison leans on the porosity (mass ∝ ε, and K, pc
depend on V_f); answers discussed: set V_f by the capillary, or measure the pore volume of the same sample at the end (saturated
mass), so ε is not a separate assumption; the front depends on ε too (rate ∝ √(K·pc/(μ·ε))). The ink is not needed for the mass
test (water works without a visible front); kept as an independent check: front and mass on the same sample give the mean
saturation behind the front (the measured counterpart of the REV's S_behind, which depends on the kr and pc shape, i.e. on m).
- Vertical strip wicking: front height and uptake mass against time per fabric width, up to equilibrium (minutes to hours, gravity).
- Through-thickness absorption (fabric laid on water): uptake per area against time, from ms if possible, and at the end.
  The final weight also tells whether water entering across the fibres leaves more trapped air (lower S_max) than along them
  (pc(S) across the fibres, `NOTES_parametrization.md`, 2026-11-30).
- Weighing at long times: total water against the capacities of the REV (plain weave: yarns full 65 g/m², everything full ~212 g/m²),
  which tells whether the gaps fill.
