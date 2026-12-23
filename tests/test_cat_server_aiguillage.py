"""Aiguillage des réponses de la radio entre plusieurs PC (cat_server.Aiguilleur)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cat_server import Aiguilleur  # noqa: E402


def trame(hexa):
    return bytes.fromhex("fefe" + hexa.replace(" ", "") + "fd")


class Aiguillage(unittest.TestCase):
    def setUp(self):
        self.a = Aiguilleur()
        self.scope, self.hamlib = object(), object()
        self.clients = [self.scope, self.hamlib]

    def test_reponse_normale(self):
        self.a.question(self.scope, trame("94 e0 14 0c"))
        self.assertEqual(self.a.destinataires(trame("e0 94 14 0c 00 55"), self.clients), [self.scope])

    def test_reponse_en_retard_rendue_a_son_pc(self):
        # Scope demande 14 0c, la radio tarde : cat_server abandonne et envoie le réglage de Hamlib
        self.a.question(self.scope, trame("94 e0 14 0c"))
        self.a.abandonner()
        self.a.question(self.hamlib, trame("94 e0 25 00 00 00 10 07 00"))
        # la réponse en retard de Scope ne doit pas partir chez Hamlib, qui attend son accord
        self.assertEqual(self.a.destinataires(trame("e0 94 14 0c 00 55"), self.clients), [self.scope])
        # l'accord du réglage revient bien à Hamlib
        self.assertEqual(self.a.destinataires(trame("e0 94 fb"), self.clients), [self.hamlib])

    def test_reponse_inconnue_epargne_qui_attend(self):
        self.a.question(self.hamlib, trame("94 e0 25 00 00 00 10 07 00"))
        self.assertEqual(self.a.destinataires(trame("e0 94 15 02 01 32"), self.clients), [self.scope])

    def test_diffusion_de_la_radio_a_tous(self):
        self.a.question(self.hamlib, trame("94 e0 03"))
        self.assertEqual(self.a.destinataires(trame("00 94 00 00 10 07 00"), self.clients), self.clients)

    def test_client_parti_oublie(self):
        self.a.question(self.scope, trame("94 e0 14 0c"))
        self.a.abandonner()
        self.a.oublier(self.scope)
        self.assertEqual(self.a.destinataires(trame("e0 94 14 0c 00 55"), [self.hamlib]), [self.hamlib])

    def test_lecture_attenuateur_un_octet(self):
        # « 11 » seul lit l'atténuateur : sa réponse « 11 00 » revient à qui l'a demandée
        self.a.question(self.scope, trame("94 e0 11"))
        self.assertEqual(self.a.destinataires(trame("e0 94 11 00"), self.clients), [self.scope])

    def test_reponse_inconnue_epargne_qui_est_dans_la_file(self):
        # Hamlib a posé sa question mais elle attend encore son tour dans la file du serveur
        self.assertEqual(self.a.destinataires(trame("e0 94 16 02 01"), self.clients, [self.hamlib]),
                         [self.scope])

    def test_reglage_attenuateur_recoit_son_accord(self):
        self.a.question(self.scope, trame("94 e0 11 20"))
        self.assertEqual(self.a.destinataires(trame("e0 94 fb"), self.clients), [self.scope])


if __name__ == "__main__":
    unittest.main()
