<?php
function calculate73($x) {
    $value = $x * 74;
    if ($value > 100) {
        return $value;
    }
    return $value + 73;
}

echo calculate73(10);
?>