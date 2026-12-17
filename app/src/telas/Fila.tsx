// Notas escaneadas esperando a consulta na SEFAZ. Uma por vez, com intervalo.
import { Ionicons } from '@expo/vector-icons';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, RefreshControl, ScrollView, Text, View } from 'react-native';

import { api, Fila as FilaDados, NotaFila } from '../api';
import { cores, estilos } from '../estilo';
import { hora } from '../formato';

type Props = { aoConsultar: (nota: NotaFila) => void; aoVoltar: () => void };

// O QR não diz o mercado nem o valor (isso só vem da SEFAZ); a chave traz o mês/ano e o CNPJ.
function descrever(chave: string): string {
  const ano = chave.slice(2, 4);
  const mes = chave.slice(4, 6);
  const cnpj = chave.slice(6, 20);
  return `Nota de ${mes}/20${ano} · CNPJ ${cnpj.slice(0, 2)}.${cnpj.slice(2, 5)}.${cnpj.slice(5, 8)}/${cnpj.slice(8, 12)}-${cnpj.slice(12)}`;
}

export default function Fila({ aoConsultar, aoVoltar }: Props) {
  const [fila, setFila] = useState<FilaDados | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [agora, setAgora] = useState(Date.now());

  const carregar = useCallback(async () => {
    setCarregando(true);
    setErro(null);
    try {
      setFila(await api.fila());
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    carregar();
  }, [carregar]);

  // Atualiza a contagem regressiva sozinha.
  useEffect(() => {
    const t = setInterval(() => setAgora(Date.now()), 15000);
    return () => clearInterval(t);
  }, []);

  const liberada = fila?.liberada_em && new Date(fila.liberada_em).getTime() > agora ? fila.liberada_em : null;

  const consultar = async (nota: NotaFila) => {
    setErro(null);
    try {
      await api.consultarDaFila(nota.id);
      aoConsultar(nota);
    } catch (e) {
      setErro((e as Error).message);
      carregar();
    }
  };

  const remover = (nota: NotaFila) =>
    Alert.alert('Tirar da fila?', 'A nota não será importada.', [
      { text: 'Cancelar', style: 'cancel' },
      {
        text: 'Tirar',
        style: 'destructive',
        onPress: () => api.removerDaFila(nota.id).then(carregar).catch((e: Error) => setErro(e.message)),
      },
    ]);

  return (
    <ScrollView style={estilos.tela} refreshControl={<RefreshControl refreshing={carregando} onRefresh={carregar} />}>
      <Text style={estilos.titulo}>Fila de notas</Text>
      <Text style={estilos.subtitulo}>
        Escaneie no mercado e importe em casa, no Wi-Fi. Uma consulta à SEFAZ a cada{' '}
        {fila?.intervalo_minutos ?? 5} min, para não ser bloqueado.
      </Text>

      {erro && (
        <View style={estilos.cartao}>
          <Text style={estilos.textoErro}>{erro}</Text>
        </View>
      )}

      {carregando && !fila && <ActivityIndicator style={{ marginTop: 24 }} />}

      {fila && fila.notas.length === 0 && (
        <View style={estilos.cartao}>
          <Text style={{ color: cores.texto }}>Nenhuma nota esperando. Tudo importado!</Text>
        </View>
      )}

      {fila && fila.notas.length > 0 && liberada && (
        <View style={[estilos.cartao, { borderColor: cores.alerta, backgroundColor: '#FFF8EC' }]}>
          <Text style={{ color: cores.alerta, fontWeight: '700' }}>Próxima consulta liberada às {hora(liberada)}</Text>
        </View>
      )}

      {fila?.notas.map((n, i) => (
        <View key={n.id} style={estilos.cartao}>
          <View style={estilos.linha}>
            <View style={{ flex: 1 }}>
              <Text style={{ color: cores.texto, fontWeight: '700' }}>{descrever(n.chave)}</Text>
              <Text style={{ color: cores.suave, fontSize: 13, marginTop: 2 }}>
                {n.criada_em ? `Escaneada em ${new Date(n.criada_em).toLocaleDateString()}` : ''}
                {n.tentativas > 0 ? ` · ${n.tentativas} tentativa${n.tentativas > 1 ? 's' : ''}` : ''}
              </Text>
            </View>
            <Pressable onPress={() => remover(n)} hitSlop={10}>
              <Ionicons name="trash-outline" size={20} color={cores.suave} />
            </Pressable>
          </View>
          {i === 0 && !liberada && (
            <Pressable style={[estilos.botao, { marginBottom: 0 }]} onPress={() => consultar(n)}>
              <Text style={estilos.botaoTexto}>Importar agora</Text>
            </Pressable>
          )}
        </View>
      ))}

      <Pressable style={estilos.botaoSecundario} onPress={aoVoltar}>
        <Text style={estilos.botaoSecundarioTexto}>Voltar</Text>
      </Pressable>
      <View style={{ height: 40 }} />
    </ScrollView>
  );
}
