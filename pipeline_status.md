# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-07T09:41:12` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4039 | 433606 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 3967 | 1059374 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 337 | 184189 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 131 | 65302 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 36 | 6273 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3868 | 655911 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 855 | 139129 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 808 | 419795 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 3221 | 17513866 | ✅ OK |


**Closings exploitables** : 92 % sur 3 jours (fenêtre t3 : 77 %, n=115) — référence 30 jours 92 % (t3 82 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 123 fichiers, 945.7 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 7.0 % d'écarts > 3 % (194/2764), seuil 30.0 %
**CLV décomposé** : prime +2.26 % · dérive +2.46 % · part de la sélection 43.0 % (n=3415)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 19.8h)
✅ **Taille du dépôt** : 0.95 Go (marge 3.05 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
