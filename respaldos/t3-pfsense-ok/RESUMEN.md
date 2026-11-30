# T3 — pfSense configurado (29-nov-2026)

## Estado verificado EN EL ROUTER (no en el host)

| Comprobación | Valor | Evidencia |
|---|---|---|
| config.xml en /cf/conf | md5 92f8014e1c953f78b3b2ee47f88fbfff, 14092 bytes | ce1_copiado.png |
| VLAN 10 (em8.10) | inet 10.10.10.1/24, vlan 10, parent em8, active | ci1.png |
| Reglas SIERRANET en rules.debug | 20 | ci1.png |
| Reglas de bloqueo SSH | 2 | ci1.png |
| Reglas con dnpipe | 12 | ch2_dnpipe.png |
| Limitadores en el kernel | 4: 10, 20, 5, 30 Mbps | ch1_pipes.png |
| rules.limiter | existe y contiene los 4 pipes | cg1.png |

## Como se aplico

1. python -I scripts/pf_verificar_antes.py configs/pfsense/pfsense-v2.xml
2. python -I scripts/make_iso.py --out gns3/images/pfsense-v2.iso configs/pfsense/pfsense-v2.xml
3. En el router: expulsar el ISO viejo, insertar el nuevo, COMPROBAR md5.
4. cp /mnt/cd/pfsense-v2.xml /cf/conf/config.xml y comprobar md5 otra vez.
5. m /tmp/config.cache y ./rc.reload_all desde /etc.
6. Verificar con dnctl pipe show, grep -c dnpipe /tmp/rules.debug, ifconfig em8.10.

## Errores que se cometieron por NO verificar la integridad

- Se diagnostico "<item>GW_ISPA1I</item>" como bug del generador. Era el eco de la
  consola sin glifo para el caracter "|". El archivo estaba bien.
- Se diagnosticaron limiters "desaparecidos" leyendo un config.xml que era el
  VIEJO, porque un umount previo dejo el ISO desmontado y el cp no copio nada.
- php -l config.xml NO valida XML (interpreta "<?xml" como PHP). Su
  "Parse error: unexpected identifier version" no indica nada sobre el XML.

## Bug real del limiter (el unico de estructura)

'queue' y 'pipe' son LISTTAGS (xmlparse.inc:29-49). La forma correcta es un
<queue> POR CADA limiter, sin envoltorio <pipe>:

    <dnshaper>
      <queue><name>LL_HOGAR</name><number>1</number>...</queue>
      <queue><name>LL_HOGARPLUS</name><number>2</number>...</queue>
    </dnshaper>

Con <dnshaper><queue><pipe>...</pipe></queue> el parser produce
['queue'][0]['pipe'][0] y read_dummynet_config() no encuentra el 'name',
asi que descarta todos los pipes y /tmp/rules.limiter nunca se genera.
