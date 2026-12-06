"""Facteurs de certitude (modèle MYCIN).

Un facteur de certitude (CF) est un nombre entre -1 et +1 :
  +1  = certain que c'est vrai
   0  = on ne sait rien
  -1  = certain que c'est faux

Ce module ne contient que des fonctions mathématiques, aucune connaissance médicale.
"""

# En dessous de ce seuil, un fait est considéré trop incertain pour
# satisfaire la prémisse d'une règle (valeur classique de MYCIN).
SEUIL_ACTIVATION = 0.2


def borner(cf: float) -> float:
    """Ramène un CF dans l'intervalle [-1, 1] (protection contre les arrondis)."""
    return max(-1.0, min(1.0, cf))


def cf_conjonction(cfs: list[float]) -> float:
    """CF d'un ET entre plusieurs prémisses : le maillon le plus faible (minimum)."""
    return min(cfs)


def cf_disjonction(cfs: list[float]) -> float:
    """CF d'un OU entre plusieurs prémisses : la plus forte (maximum)."""
    return max(cfs)


def cf_conclusion(cf_regle: float, cf_premisses: float) -> float:
    """CF apporté par une règle à sa conclusion :
    CF(conclusion) = CF(règle) x CF(prémisses)."""
    return borner(cf_regle * cf_premisses)


def combiner(cf1: float, cf2: float) -> float:
    """Combine deux CF obtenus par deux règles différentes pour la même conclusion.

    - deux positifs : CF1 + CF2 x (1 - CF1)       (les preuves se renforcent)
    - deux négatifs : CF1 + CF2 x (1 + CF1)       (les doutes se renforcent)
    - signes opposés : (CF1 + CF2) / (1 - min(|CF1|, |CF2|))
    """
    if cf1 >= 0 and cf2 >= 0:
        return borner(cf1 + cf2 * (1 - cf1))
    if cf1 < 0 and cf2 < 0:
        return borner(cf1 + cf2 * (1 + cf1))
    # Signes opposés. Cas limite +1 et -1 : contradiction totale, on renvoie 0.
    denominateur = 1 - min(abs(cf1), abs(cf2))
    if denominateur == 0:
        return 0.0
    return borner((cf1 + cf2) / denominateur)
