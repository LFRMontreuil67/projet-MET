#
# expositions_temporaires.py : page d'accueil de la catégorie 'Expositions Temporaires'.
# Portail email : si le visiteur est reconnu (email présent dans le survey),
# ses offres Gold lui sont proposées en priorité, avec des œuvres recommandées.
#

from utils import utils

utils.render_offres_landing_page(
    page_title="Expositions Temporaires",
    type_offre="Exposition temporaire",
    niveau_cible="Gold",
)
