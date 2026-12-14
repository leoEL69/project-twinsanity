# Iluminação de cenários e personagens na RC09

Abra o [comparador local](../analysis/rc09/Comparar%20RC09.html) no navegador. Na **Praia**, acompanhe a luz nas ondulações da areia. Em **Pátio**, confira as pedras junto à grama e as áreas iluminadas pelos postes. Em **Gelo**, observe a parede à direita e a transição entre o clarão da neve e sua sombra. As duas imagens de cada cena foram desenhadas em 4×. O jogo usa os mesmos dados de geometria, animação e textura do disco como ponto de partida.

## Luz do cenário

A [rotina de iluminação](../native/platform/nativeee/host/scenery_light.h) calcula uma segunda cor por vértice a partir da malha estática e da iluminação pintada na fase. O cálculo ocorre ao preparar a peça, com a escala em 2× ou mais. O modo 1× usa o desenho anterior.

- Cada triângulo contribui com o ângulo da superfície em relação ao alto e com a incidência de uma luz lateral mais quente. O preenchimento difuso é mais frio e mais intenso nas sombras.
- Para estimar se um ponto está em uma reentrância, o cálculo compara as arestas vizinhas com o plano tangente local. Uma quina voltada para dentro recebe menos luz do céu. Um vértice claro também contribui com uma pequena parcela de cor para os vizinhos mais escuros.
- As cópias de uma posição nas tiras da mesma peça compartilham essa estimativa. Cada lado conserva as próprias coordenadas de textura, a cor original como base e a transparência. O ajuste por canal fica entre −15 e +32 unidades de modulação. Preto, vértices de brilho máximo a partir de 240 e alfa abaixo de 96 ficam intactos.
- O [renderizador](../native/platform/nativeee/host/graphics_scene.cpp) usa as cores adicionais no passe opaco de base, tanto nos triângulos recortados pela CPU quanto nas malhas da GPU. O custo permanente é de quatro bytes por vértice preparado. Reflexos, materiais em rolagem, sombras projetadas, transparências e a interface conservam seus passes próprios.

A estimativa depende do relevo e da densidade dos polígonos em cada peça. Uma parede plana com poucos pontos tem menos variação. Uma peça vizinha independente não entra no cálculo. O jogo conserva o sistema original de sombras em movimento.

## Luz nos personagens

A [luz dos personagens](../native/engine/games/slus_20909_crash_twinsanity/hle/graphics/portrait_light.h) usa os eixos da projeção atual e as normais depois da animação. Quando disponível, a normal ponderada das juntas acompanha a dobra entre os ossos. A luz superior lateral modela o rosto e o reflexo nos contornos separa áreas escuras do fundo. O ganho se reduz em cada canal perto da saturação. A cor é calculada antes de montar os novos triângulos da [malha articulada](modelos.md).

As duas páginas das íris têm variações radiais de verde e um anel interno mais quente. Os detalhes diminuem quando o olho ocupa menos espaço na tela. Pupila, reflexos e direção do olhar continuam vinculados à animação.

## Como comparar

No processo de teste, use `TE_GFX_SCENE_LIGHT=0` para desativar a nova luz das superfícies, `TE_GFX_ACTOR_LIGHT=0` para retirar a nova luz dos personagens ou `TE_GFX_IRIS_DETAIL=0` para retomar a íris da RC08. A variável `TE_GFX_SCENE_TRACE=1` registra a quantidade de desenhos e vértices enviados com o novo tratamento. Uma peça pode aparecer em vários desenhos. Essas contagens incluem as repetições.

O [teste isolado](../tools/test_scenery_light.py) cobre a resposta a reentrâncias e saliências, o sentido das faces, as tiras, os limites de cor, o alfa, projeções inválidas e o alinhamento entre o personagem e a câmera. Para repetir, escolha uma pasta de saída nova.

```powershell
python -B tools/test_scenery_light.py --out analysis/rc09/luz-nova
```
