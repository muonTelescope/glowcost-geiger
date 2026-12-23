// Counts SBM-20 hits: a parallel beam across the tube, any ionisation in the gas is one count.
// geiger FILE.gdml particle energy_MeV events seed [TRACKS.txt]
// TRACKS.txt gets, for every counted event: E <eV left in the gas> <where the first charged particle in the gas was born>, then one line per step: track, particle, start, end (mm), eV left in the gas
#include "G4RunManager.hh"
#include "G4GDMLParser.hh"
#include "G4VUserDetectorConstruction.hh"
#include "G4VUserPrimaryGeneratorAction.hh"
#include "G4UserEventAction.hh"
#include "G4UserSteppingAction.hh"
#include "G4VUserActionInitialization.hh"
#include "G4VModularPhysicsList.hh"
#include "G4EmStandardPhysics_option4.hh"
#include "G4ParticleGun.hh"
#include "G4ParticleTable.hh"
#include "G4ProductionCuts.hh"
#include "G4Region.hh"
#include "G4LogicalVolumeStore.hh"
#include "G4PhysicalVolumeStore.hh"
#include "G4SystemOfUnits.hh"
#include "G4Step.hh"
#include "Randomize.hh"
#include <cstdio>
#include <string>
#include <vector>
#include "G4Track.hh"
#include "G4VTouchable.hh"
static double edep; static long hits, bad; static FILE* out; static std::string born; struct Seg { int id; std::string p; G4ThreeVector a, b; double e; }; static std::vector<Seg> segs; static const double BW = 24*mm, BL = 130*mm;
struct Det : G4VUserDetectorConstruction { G4VPhysicalVolume* w; G4VPhysicalVolume* Construct() override {
  auto r = new G4Region("tube"); auto c = new G4ProductionCuts; c->SetProductionCut(0.5*um); r->SetProductionCuts(c);
  for (auto n : {"Shell","Gas","Anode"}) { auto v = G4LogicalVolumeStore::GetInstance()->GetVolume(n); r->AddRootLogicalVolume(v); }
  return w; } };
struct Phys : G4VModularPhysicsList { Phys(){ RegisterPhysics(new G4EmStandardPhysics_option4(0)); SetDefaultCutValue(0.05*mm);} };
struct Gen : G4VUserPrimaryGeneratorAction { G4ParticleGun g{1}; Gen(const char*p,double e){ g.SetParticleDefinition(G4ParticleTable::GetParticleTable()->FindParticle(p)); g.SetParticleEnergy(e*MeV); g.SetParticleMomentumDirection({0,-1,0}); }
  void GeneratePrimaries(G4Event*e) override { g.SetParticlePosition({(G4UniformRand()-.5)*BW, 20*mm, (G4UniformRand()-.5)*BL}); g.GeneratePrimaryVertex(e);} };
struct Ev : G4UserEventAction { void BeginOfEventAction(const G4Event*) override {edep=0; segs.clear(); born.clear();} void EndOfEventAction(const G4Event*) override { if(edep>20*eV) { hits++; if(out) { fprintf(out,"E %.0f %s\n",edep/eV,born.empty()?"beam":born.c_str()); for(auto&s:segs) fprintf(out,"%d %s %.3f %.3f %.3f %.3f %.3f %.3f %.1f\n",s.id,s.p.c_str(),s.a.x(),s.a.y(),s.a.z(),s.b.x(),s.b.y(),s.b.z(),s.e); } } } };
struct St : G4UserSteppingAction { void UserSteppingAction(const G4Step*s) override { static const G4LogicalVolume* gas = G4LogicalVolumeStore::GetInstance()->GetVolume("Gas");
  bool in = s->GetPreStepPoint()->GetTouchableHandle()->GetVolume()->GetLogicalVolume()==gas; double e = in ? s->GetTotalEnergyDeposit() : 0; edep += e; if(!out) return; auto t = s->GetTrack();
  if(in && born.empty() && t->GetDefinition()->GetPDGCharge()!=0) born = t->GetParentID() ? t->GetLogicalVolumeAtVertex()->GetName() : "beam";
  segs.push_back({t->GetTrackID(), t->GetDefinition()->GetParticleName(), s->GetPreStepPoint()->GetPosition(), s->GetPostStepPoint()->GetPosition(), e/eV}); } };
struct Act : G4VUserActionInitialization { const char*p; double e; void Build() const override { SetUserAction(new Gen(p,e)); SetUserAction(new Ev); SetUserAction(new St);} };
int main(int c, char**a){ if(c>6) out = fopen(a[6],"w"); long n = atol(a[4]); G4Random::setTheSeed(atol(a[5]));
  G4GDMLParser gp; gp.SetStripFlag(true); gp.Read(a[1], false);
  G4RunManager rm; auto d = new Det; d->w = gp.GetWorldVolume(); rm.SetUserInitialization(d); rm.SetUserInitialization(new Phys);
  auto ac = new Act; ac->p = a[2]; ac->e = atof(a[3]); rm.SetUserInitialization(ac); rm.Initialize();
  for (auto v : *G4PhysicalVolumeStore::GetInstance()) if (v->CheckOverlaps(2000, 1e-4*mm, false)) bad++;
  rm.BeamOn((G4int)n);
  double A = BW*BL/cm2, eff = A*hits/n; printf("RESULT %s %s %s n=%ld hits=%ld area_cm2=%.5f err=%.5f overlaps=%ld\n", a[1], a[2], a[3], n, hits, eff, hits?eff/std::sqrt((double)hits):0, bad); }
