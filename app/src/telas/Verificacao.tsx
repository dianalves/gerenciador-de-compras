// Depois de ler o QR: a nota entra na fila (sem acessar a SEFAZ).
// Em casa, no Wi-Fi, dá para consultar na hora; fora de casa ela espera na fila.
// A SEFAZ bloqueia o IP por 30–60 min com consultas pelos dados móveis ou em sequência.
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, Text, View } from 'react-native';

import { api, CompraResumo, NotaFila } from '../api';
import { cores, estilos } from '../estilo';
import { hora, reais } from '../formato';

type Props = {
  link: string;
  aoConsultar: (nota: NotaFila) => void;
  aoEscanearOutro: () => void;
  aoVerFila: () => void;
  aoInicio: () => void;
};

export default function Verificacao({ link, aoConsultar, aoEscanearOutro, aoVerFila, aoInicio }: Props) {
  const [existente, setExistente] = useState<CompraResumo | null>(null);
  const [naFila, setNaFila] = useState<{ nota: NotaFila; liberada_em: string | null } | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [tentativa, setTentativa] = useState(0);
  const [abrindo, setAbrindo] = useState(false);

  useEffect(() => {
    setErro(null);
    api
      .escanear(link)
      .then((r) => (r.tipo === 'cadastrada' ? setExistente(r.compra) : setNaFila(r)))
      .catch((e: Error) => setErro(e.message));
  }, [link, tentativa]);

  const consultar = async () => {
    if (!naFila) return;
    setAbrindo(true);
    setErro(null);
    try {
      await api.consultarDaFila(naFila.nota.id);
      aoConsultar(naFila.nota);
    } catch (e) {
      setErro((e as Error).message);
      setAbrindo(false);
    }
  };

  if (existente) {
    return (
      <View style={estilos.tela}>
        <Text style={estilos.titulo}>Essa nota já está cadastrada</Text>
        <Text style={estilos.subtitulo}>Não precisa consultar a SEFAZ de novo.</Text>
        <View style={estilos.cartao}>
          <Text style={{ fontSize: 16, fontWeight: '700', color: cores.texto }}>
            {existente.estabelecimento}
          </Text>
          <Text style={{ color: cores.suave, marginBottom: 8 }}>
            {existente.data_emissao ? new Date(existente.data_emissao).toLocaleDateString() : ''} ·{' '}
            {existente.quantidade_itens} itens · compra #{existente.id}
          </Text>
          <Text style={{ fontSize: 28, fontWeight: '700', color: cores.texto }}>
            {reais(existente.valor_total)}
          </Text>
        </View>
        <Pressable style={estilos.botao} onPress={aoEscanearOutro}>
          <Text style={estilos.botaoTexto}>Escanear outro cupom</Text>
        </Pressable>
        <Pressable style={estilos.botaoSecundario} onPress={aoInicio}>
          <Text style={estilos.botaoSecundarioTexto}>Voltar ao início</Text>
        </Pressable>
      </View>
    );
  }

  if (naFila) {
    const liberada = naFila.liberada_em;
    return (
      <View style={estilos.tela}>
        <Text style={estilos.titulo}>Nota guardada ✓</Text>
        <Text style={estilos.subtitulo}>Ela fica na fila até você importar.</Text>

        <View style={estilos.cartao}>
          <Text style={{ color: cores.texto, fontWeight: '700', marginBottom: 4 }}>Está em casa, no Wi-Fi?</Text>
          <Text style={{ color: cores.suave }}>
            Pode consultar a SEFAZ agora. Nos dados móveis a SEFAZ costuma bloquear: deixe na fila e
            importe quando chegar em casa.
          </Text>
        </View>

        {erro && (
          <View style={estilos.cartao}>
            <Text style={estilos.textoErro}>{erro}</Text>
          </View>
        )}

        {liberada ? (
          <View style={[estilos.cartao, { borderColor: cores.alerta }]}>
            <Text style={{ color: cores.alerta, fontWeight: '700' }}>
              Próxima consulta liberada às {hora(liberada)}
            </Text>
            <Text style={{ color: cores.suave, marginTop: 4 }}>
              Uma nota por vez, com intervalo, para a SEFAZ não bloquear.
            </Text>
          </View>
        ) : (
          <Pressable style={estilos.botao} onPress={consultar} disabled={abrindo}>
            <Text style={estilos.botaoTexto}>{abrindo ? 'Abrindo...' : 'Consultar na SEFAZ agora'}</Text>
          </Pressable>
        )}
        <Pressable style={liberada ? estilos.botao : estilos.botaoSecundario} onPress={aoEscanearOutro}>
          <Text style={liberada ? estilos.botaoTexto : estilos.botaoSecundarioTexto}>
            Deixar na fila e escanear outro
          </Text>
        </Pressable>
        <Pressable style={estilos.botaoSecundario} onPress={aoVerFila}>
          <Text style={estilos.botaoSecundarioTexto}>Ver fila de notas</Text>
        </Pressable>
        <Pressable style={estilos.botaoSecundario} onPress={aoInicio}>
          <Text style={estilos.botaoSecundarioTexto}>Voltar ao início</Text>
        </Pressable>
      </View>
    );
  }

  if (erro) {
    return (
      <View style={estilos.tela}>
        <Text style={[estilos.titulo, { color: cores.erro }]}>Não consegui guardar a nota</Text>
        <View style={estilos.cartao}>
          <Text style={estilos.textoErro}>{erro}</Text>
        </View>
        <Pressable style={estilos.botao} onPress={() => setTentativa((n) => n + 1)}>
          <Text style={estilos.botaoTexto}>Tentar de novo</Text>
        </Pressable>
        <Pressable style={estilos.botaoSecundario} onPress={aoInicio}>
          <Text style={estilos.botaoSecundarioTexto}>Voltar ao início</Text>
        </Pressable>
      </View>
    );
  }

  return (
    <View style={[estilos.tela, { justifyContent: 'center', alignItems: 'center' }]}>
      <ActivityIndicator size="large" />
      <Text style={{ marginTop: 12, color: cores.suave }}>Guardando a nota...</Text>
    </View>
  );
}
