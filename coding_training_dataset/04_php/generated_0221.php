<?php
function calculate21($x) {
    $value = $x * 22;
    if ($value > 100) {
        return $value;
    }
    return $value + 21;
}

echo calculate21(10);
?>