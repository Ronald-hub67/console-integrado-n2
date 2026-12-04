from datetime import datetime
from unittest import mock

from django.test import RequestFactory, SimpleTestCase

from .services import clean_samba_comment, get_client_ip, next_dns_serial, parse_samba_users


class ClientIpTests(SimpleTestCase):
    """IP gravado no AuditLog atras do proxy HTTPS (Apache)."""

    def setUp(self):
        self.rf = RequestFactory()

    def test_via_proxy_usa_ip_adicionado_pelo_apache(self):
        req = self.rf.get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="192.168.56.1")
        self.assertEqual(get_client_ip(req), "192.168.56.1")

    def test_via_proxy_ignora_valor_forjado_pelo_cliente(self):
        req = self.rf.get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="10.9.9.9, 192.168.100.20")
        self.assertEqual(get_client_ip(req), "192.168.100.20")

    def test_acesso_direto_ignora_cabecalho(self):
        req = self.rf.get("/", REMOTE_ADDR="192.168.100.20", HTTP_X_FORWARDED_FOR="10.9.9.9")
        self.assertEqual(get_client_ip(req), "192.168.100.20")


def _zone(serial):
    return (
        "$TTL    3600\n"
        "@       IN      SOA     ns1.empresa.test. admin.empresa.test. (\n"
        f"                        {serial}      ; Serial\n"
        "                        3600            ; Refresh\n"
    )


class DnsSerialTests(SimpleTestCase):
    """C: o serial precisa subir em toda publicacao, inclusive na exclusao."""

    def _now(self, y, m, d, h=10):
        patcher = mock.patch("dashboard.services.datetime")
        fake = patcher.start()
        self.addCleanup(patcher.stop)
        fake.now.return_value = datetime(y, m, d, h)

    def test_mesma_hora_incrementa(self):
        # Antes: duas alteracoes na mesma hora geravam o mesmo serial
        self._now(2026, 12, 3, 21)
        self.assertEqual(next_dns_serial(_zone(2026120321)), 2026120322)

    def test_novo_dia_reinicia_contador(self):
        self._now(2026, 12, 4)
        self.assertEqual(next_dns_serial(_zone(2026120321)), 2026120400)

    def test_sequencia_de_publicacoes(self):
        self._now(2026, 12, 4)
        s1 = next_dns_serial(_zone(2026120321))
        s2 = next_dns_serial(_zone(s1))
        s3 = next_dns_serial(_zone(s2))
        self.assertEqual([s1, s2, s3], [2026120400, 2026120401, 2026120402])

    def test_usa_maior_serial_entre_zonas(self):
        self._now(2026, 12, 4)
        self.assertEqual(next_dns_serial(_zone(2026120405), _zone(2026120409)), 2026120410)

    def test_sem_zona_publicada(self):
        self._now(2026, 12, 4)
        self.assertEqual(next_dns_serial("", ""), 2026120400)


class SambaValidacaoTests(SimpleTestCase):
    """Opcao 9: nada digitado no painel pode virar diretiva no smb.conf (que roda como root)."""

    def test_comentario_com_quebra_de_linha_nao_injeta_diretiva(self):
        c = clean_samba_comment("Pasta\n   root preexec = /bin/sh -c id")
        self.assertNotIn("\n", c)
        self.assertNotIn("=", c)

    def test_comentario_mantem_acentos(self):
        self.assertEqual(clean_samba_comment("Coordenação (TI) - 2026"), "Coordenação (TI) - 2026")

    def test_usuario_com_quebra_de_linha_e_recusado(self):
        users, err = parse_samba_users("ronald\nforce user = root", require_existing=False)
        self.assertTrue(err)
        self.assertEqual(users, [])

    def test_lista_de_usuarios_normalizada(self):
        users, err = parse_samba_users("n2smb_rw, n2smb_ro  n2smb_rw", require_existing=False)
        self.assertEqual(err, "")
        self.assertEqual(users, ["n2smb_rw", "n2smb_ro"])

    def test_usuario_inexistente_e_recusado(self):
        _, err = parse_samba_users("usuario_que_nao_existe_n2")
        self.assertIn("não existe", err)
