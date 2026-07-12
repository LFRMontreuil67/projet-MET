#
# evenements.py : page d'accueil de la catégorie 'Evènements'.
# Portail email : si le visiteur est reconnu (email présent dans le survey),
# ses offres Platinium lui sont proposées en priorité, avec des œuvres recommandées.
#

from utils import utils

utils.render_offres_landing_page(
    page_title="Evènements",
    type_offre="Evènements",
    niveau_cible="Platinium",
)
