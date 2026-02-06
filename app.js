const trainBtn = document.getElementById('trainBtn');
const trainingStatus = document.getElementById('trainingStatus');
const predictForm = document.getElementById('predictForm');
const predictionResult = document.getElementById('predictionResult');

let model = null;
let featureMeans = null;
let featureStd = null;
let targetMean = null;
let targetStd = null;

const trainingData = [
  { size: 850, bedrooms: 1, price: 170000 },
  { size: 1000, bedrooms: 2, price: 210000 },
  { size: 1200, bedrooms: 2, price: 245000 },
  { size: 1400, bedrooms: 3, price: 300000 },
  { size: 1600, bedrooms: 3, price: 340000 },
  { size: 1800, bedrooms: 4, price: 395000 },
  { size: 2100, bedrooms: 4, price: 460000 },
  { size: 2400, bedrooms: 5, price: 540000 },
  { size: 2800, bedrooms: 5, price: 620000 }
];

function standardizeFeatures(featureTensor) {
  const centered = featureTensor.sub(featureMeans);
  return centered.div(featureStd);
}

async function trainModel() {
  trainingStatus.textContent = 'Training model...';
  trainingStatus.className = 'status';
  trainBtn.disabled = true;

  const features = tf.tensor2d(trainingData.map((d) => [d.size, d.bedrooms]));
  const targets = tf.tensor2d(trainingData.map((d) => [d.price]));

  featureMeans = features.mean(0);
  featureStd = tf.moments(features, 0).variance.sqrt().add(1e-7);
  const normalizedFeatures = standardizeFeatures(features);

  targetMean = targets.mean(0);
  targetStd = tf.moments(targets, 0).variance.sqrt().add(1e-7);
  const normalizedTargets = targets.sub(targetMean).div(targetStd);

  model = tf.sequential();
  model.add(tf.layers.dense({ units: 1, inputShape: [2] }));

  model.compile({
    optimizer: tf.train.adam(0.1),
    loss: 'meanSquaredError'
  });

  await model.fit(normalizedFeatures, normalizedTargets, {
    epochs: 160,
    shuffle: true,
    verbose: 0
  });

  features.dispose();
  targets.dispose();
  normalizedFeatures.dispose();
  normalizedTargets.dispose();

  trainingStatus.textContent = 'Model trained successfully! Ready for predictions.';
  trainingStatus.className = 'status success';
  trainBtn.disabled = false;
}

function formatCurrency(value) {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0
  }).format(value);
}

function predictPrice(size, bedrooms) {
  const inputTensor = tf.tensor2d([[size, bedrooms]]);
  const normalizedInput = standardizeFeatures(inputTensor);
  const normalizedPrediction = model.predict(normalizedInput);
  const denormalizedPrediction = normalizedPrediction.mul(targetStd).add(targetMean);

  const predictedValue = denormalizedPrediction.dataSync()[0];

  inputTensor.dispose();
  normalizedInput.dispose();
  normalizedPrediction.dispose();
  denormalizedPrediction.dispose();

  return predictedValue;
}

trainBtn.addEventListener('click', async () => {
  try {
    await trainModel();
  } catch (error) {
    trainingStatus.textContent = 'Training failed. Please refresh and try again.';
    trainingStatus.className = 'status error';
    trainBtn.disabled = false;
    console.error(error);
  }
});

predictForm.addEventListener('submit', (event) => {
  event.preventDefault();

  if (!model) {
    predictionResult.textContent = 'Please train the model before predicting.';
    predictionResult.className = 'result error';
    return;
  }

  const size = Number(document.getElementById('sizeInput').value);
  const bedrooms = Number(document.getElementById('bedroomInput').value);

  const prediction = predictPrice(size, bedrooms);
  predictionResult.textContent = `Estimated price: ${formatCurrency(prediction)}`;
  predictionResult.className = 'result success';
});
