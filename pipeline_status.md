# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-05T09:19:02` (UTC)

**Verdict : 2 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4033 | 400666 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 3967 | 1059374 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 336 | 183897 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 130 | 64749 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 14 | 2506 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3868 | 655911 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 844 | 137287 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 796 | 413308 | ⏳ FIGÉ |
| Courbes live reconstruites | `book_curves_live.jsonl` | 1631 | 12452549 | ✅ OK |


**Closings exploitables** : 88 % sur 3 jours (fenêtre t3 : 72 %, n=83) — référence 30 jours 92 % (t3 83 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 119 fichiers, 1023.3 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 7.6 % d'écarts > 3 % (211/2782), seuil 30.0 %
**CLV décomposé** : prime +2.26 % · dérive +2.46 % · part de la sélection 43.0 % (n=3415)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 27.8h)
✅ **Taille du dépôt** : 0.88 Go (marge 3.12 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
