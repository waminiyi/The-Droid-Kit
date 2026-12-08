# <ID> — Bug : <titre>

- Slug : <slug>
- Sévérité : bloquant | majeur | mineur
- Verdict : à évaluer

> Flux bug : /sdd-bug-assess (lecture seule : sections Rapport → Plan) → /sdd-bug-fix (Correctif) → /sdd-bug-test (Vérification).
> Verdict possibles : à évaluer · bug confirmé · pas un bug · infos manquantes. /sdd-bug-fix exige « bug confirmé ».

## Rapport
<le texte du rapport, tel quel>

## Symptôme
<ce qui est observé, où, version>

## Reproduction
<étapes rejouables : commande, test ou manipulation ; Attendu : … · Obtenu : …>

## Analyse
<chemins de code suspects (fichier:ligne), cause racine, hypothèses écartées>

## Périmètre du correctif
<fichiers que le correctif a le droit de toucher, un par ligne en `code` ; les sous-tâches y sont limitées>

## Plan de correction
<test de non-régression (couche la plus basse possible), changement minimal, autres occurrences du motif, risques>

## Correctif
<rempli par /sdd-bug-fix : changement, test ajouté, extensions de périmètre et pourquoi>

## Vérification
<rempli par /sdd-bug-test : reproduction rejouée, résultats ; dernière ligne `Verdict : résolu` ou `Verdict : non résolu`>

## Leçon
<une ligne pour la section Pitfalls de project.md si généralisable>
