from django.contrib import admin
from .models import AuditLog, DnsRecord, DhcpReservation, SambaShare, VdiInstance

admin.site.register(AuditLog)
admin.site.register(DnsRecord)
admin.site.register(DhcpReservation)
admin.site.register(SambaShare)
admin.site.register(VdiInstance)
