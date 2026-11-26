<?php
function calculate79($x) {
    $value = $x * 80;
    if ($value > 100) {
        return $value;
    }
    return $value + 79;
}

echo calculate79(10);
?>