from django.db import models


class AuditLog(models.Model):
    timestamp = models.DateTimeField(auto_now_add=True)
    username = models.CharField(max_length=150)
    role = models.CharField(max_length=50, default="Desconhecido")
    source_ip = models.CharField(max_length=64, default="127.0.0.1")
    module = models.CharField(max_length=40)
    action = models.CharField(max_length=80)
    target = models.CharField(max_length=160, blank=True, default="")
    status = models.CharField(max_length=20, default="SUCESSO")
    details = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"[{self.timestamp:%Y-%m-%d %H:%M:%S}] {self.username} - {self.module}:{self.action} ({self.status})"


class DnsRecord(models.Model):
    RECORD_TYPES = [
        ("A", "A (IPv4)"),
        ("CNAME", "CNAME (Alias)"),
    ]
    hostname = models.CharField(max_length=63, unique=True)
    record_type = models.CharField(max_length=10, choices=RECORD_TYPES, default="A")
    target_value = models.CharField(max_length=120)
    create_ptr = models.BooleanField(default=True)
    created_by = models.CharField(max_length=150, default="sistema")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["hostname"]

    def __str__(self):
        return f"{self.hostname}.empresa.test ({self.record_type} -> {self.target_value})"


class DhcpReservation(models.Model):
    hostname = models.CharField(max_length=63)
    mac_address = models.CharField(max_length=17, unique=True)
    ip_address = models.GenericIPAddressField(protocol="IPv4", unique=True)
    description = models.CharField(max_length=160, blank=True, default="")
    created_by = models.CharField(max_length=150, default="sistema")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ip_address"]

    def __str__(self):
        return f"{self.hostname} ({self.mac_address} -> {self.ip_address})"


class SambaShare(models.Model):
    name = models.CharField(max_length=64, unique=True)
    path = models.CharField(max_length=255)
    comment = models.CharField(max_length=160, default="Compartilhamento Corporativo")
    valid_users = models.CharField(max_length=200, default="ronald")
    # Usuarios de valid_users que podem gravar mesmo com read_only=True
    write_list = models.CharField(max_length=200, blank=True, default="")
    # Cota rigida em MB (0 = sem cota); aplicada por /usr/local/sbin/n2-samba-cota
    quota_mb = models.PositiveIntegerField(default=0)
    read_only = models.BooleanField(default=False)
    browseable = models.BooleanField(default=True)
    created_by = models.CharField(max_length=150, default="sistema")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"\\\\192.168.100.10\\{self.name}"


class VdiInstance(models.Model):
    instance_name = models.CharField(max_length=64, unique=True)
    owner = models.CharField(max_length=64)
    profile = models.CharField(max_length=32, default="perfil-leve")
    rdp_port = models.IntegerField(unique=True)
    status = models.CharField(max_length=32, default="PROVISIONED")
    uuid = models.CharField(max_length=64, blank=True, default="")
    created_by = models.CharField(max_length=150, default="sistema")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.instance_name} ({self.owner} - RDP:{self.rdp_port})"
